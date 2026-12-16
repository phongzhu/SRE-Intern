from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.notifications.services.notifications import notify
from apps.scheduling.selectors import schedule_rows

from .forms import ActivityForm, AssignmentForm, FeedbackForm, ProgressForm, TaskFieldsForm
from .models import Task, TaskActivity, TaskAttachment
from .selectors import assignable_interns, task_access, visible_tasks

SUMMARY_LABELS = {'today': 'Today', 'pending': 'Pending', 'in_progress': 'In Progress',
        'completed': 'Completed', 'ad_hoc': 'Ad Hoc'}


def parse_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def audit(user, task, action, description, **values):
    record_event(actor=user, module=AuditEvent.Module.TASKS, action=action, description=description,
                 target=task, **values)


def save_assignment(user, task, *, self_recorded=False):
    task.created_by = user
    task.save()
    TaskActivity.objects.create(task=task, actor=user, kind=TaskActivity.Kind.CREATED, status=task.status)
    audit(user, task, AuditEvent.Action.CREATE, 'Recorded ad hoc task' if self_recorded else 'Assigned task',
          new={'intern_id': task.intern_id, 'kind': task.kind, 'status': task.status})
    if not self_recorded:
        notify(users=[task.intern], title='New task assigned', message=task.title,
               source='Tasks', target_url=reverse('tasks:detail', args=[task.pk]))


@login_required
@require_GET
def home(request):
    role = task_access(request.user)
    tasks = visible_tasks(request.user, role)
    today = timezone.localdate()
    totals = tasks.aggregate(
        today=Count('pk', filter=Q(work_date=today)),
        pending=Count('pk', filter=Q(status=Task.Status.PENDING)),
        in_progress=Count('pk', filter=Q(status=Task.Status.IN_PROGRESS)),
        completed=Count('pk', filter=Q(status=Task.Status.COMPLETED)),
        ad_hoc=Count('pk', filter=Q(kind=Task.Kind.AD_HOC)),
    )
    query = request.GET.get('q', '').strip()[:160]
    if query:
        tasks = tasks.filter(Q(title__icontains=query) | Q(description__icontains=query))
    for field, choices in (('kind', Task.Kind), ('priority', Task.Priority), ('status', Task.Status)):
        value = request.GET.get(field)
        if value in choices.values:
            tasks = tasks.filter(**{field: value})
    work_date = parse_date(request.GET.get('work_date'))
    if work_date:
        tasks = tasks.filter(work_date=work_date)
    interns = assignable_interns(request.user, role) if role != 'intern' else None
    intern = request.GET.get('intern', '')
    if interns is not None and intern.isascii() and intern.isdecimal() and len(intern) < 19:
        tasks = tasks.filter(intern_id=intern)
    return render(request, 'tasks/home.html', {
        'role': role, 'page': Paginator(tasks, 25).get_page(request.GET.get('page')),
        'totals': [(SUMMARY_LABELS[key], count) for key, count in totals.items()],
        'statuses': Task.Status.choices, 'kinds': Task.Kind.choices, 'priorities': Task.Priority.choices,
        'interns': interns, 'query': query,
    })


@login_required
@require_GET
def workload(request):
    role = task_access(request.user)
    if role == 'intern':
        raise PermissionDenied
    ids = [value for value in request.GET.getlist('interns')
           if value.isascii() and value.isdecimal() and len(value) < 19]
    tasks = visible_tasks(request.user, role).exclude(status=Task.Status.COMPLETED).select_related(None)
    interns = assignable_interns(request.user, role).filter(pk__in=ids).prefetch_related(
        Prefetch('tasks', queryset=tasks.order_by('work_date', 'pk'), to_attr='open_tasks')
    )
    return render(request, 'tasks/workload.html', {'selected_interns': interns})


@login_required
@require_GET
def availability(request):
    role = task_access(request.user)
    if role == 'intern':
        raise PermissionDenied
    work_date = parse_date(request.GET.get('work_date'))
    ids = request.GET.getlist('intern')
    if not work_date or not ids or len(ids) > 100 or any(
        not value.isascii() or not value.isdecimal() or len(value) >= 19 for value in ids
    ):
        return JsonResponse({'rows': []}, status=400)
    interns = list(assignable_interns(request.user, role).filter(pk__in=ids))
    if len(interns) != len(set(map(int, ids))):
        raise PermissionDenied
    return JsonResponse({'rows': [
        {'intern': intern.get_full_name() or intern.username, 'availability': cells[0].label, 'hours': cells[0].hours}
        for intern, cells in schedule_rows(interns, [work_date])
    ]})


@login_required
@require_http_methods(['GET', 'POST'])
def assign(request):
    role = task_access(request.user)
    if role == 'intern':
        raise PermissionDenied
    interns = assignable_interns(request.user, role)
    form = AssignmentForm(request.POST if request.method == 'POST' else None, interns=interns,
                          initial={'work_date': timezone.localdate()})
    availability = []
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        availability = schedule_rows(data['interns'], [data['work_date']])
        has_conflicts = any(not cells[0].is_working for _, cells in availability)
        if request.POST.get('intent') != 'preview' and (not has_conflicts or request.POST.get('confirm_unscheduled') == 'on'):
            with transaction.atomic():
                for intern in data['interns']:
                    task = Task(intern=intern, **{key: value for key, value in data.items() if key != 'interns'})
                    save_assignment(request.user, task)
            messages.success(request, 'Task assignments saved.')
            return redirect('tasks:home')
        if has_conflicts and request.POST.get('intent') != 'preview':
            form.add_error(None, 'Confirm the schedule exception before assigning.')
    return render(request, 'tasks/form.html', {
        'form': form, 'page_title': 'Assign task', 'button': 'Assign task', 'show_availability': True,
        'availability': availability,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def log_activity(request):
    if task_access(request.user) != 'intern':
        raise PermissionDenied
    form = ActivityForm(request.POST if request.method == 'POST' else None, initial={'work_date': timezone.localdate()})
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            task = form.save(commit=False)
            task.intern = request.user
            task.kind = Task.Kind.AD_HOC
            save_assignment(request.user, task, self_recorded=True)
        return redirect('tasks:detail', pk=task.pk)
    return render(request, 'tasks/form.html', {'form': form, 'page_title': 'Log ad hoc task', 'button': 'Log task'})


@login_required
@require_GET
def detail(request, pk):
    role = task_access(request.user)
    task = get_object_or_404(visible_tasks(request.user, role), pk=pk)
    return render_detail(request, task, role)


def render_detail(request, task, role, form=None):
    return render(request, 'tasks/detail.html', {
        'task': task, 'role': role, 'activity': task.activity.select_related('actor').prefetch_related('attachments'),
        'form': form or (ProgressForm(initial={'status': task.status}) if role == 'intern' else FeedbackForm()),
    })


@login_required
@require_http_methods(['GET', 'POST'])
@transaction.atomic
def edit(request, pk):
    role = task_access(request.user)
    if role == 'intern':
        raise PermissionDenied
    task = get_object_or_404(visible_tasks(request.user, role).select_for_update(of=('self',)), pk=pk)
    form = TaskFieldsForm(request.POST if request.method == 'POST' else None, instance=task)
    if request.method == 'POST' and form.is_valid():
        if form.has_changed():
            form.save()
            TaskActivity.objects.create(task=task, actor=request.user, kind=TaskActivity.Kind.EDITED, status=task.status)
            audit(request.user, task, AuditEvent.Action.UPDATE, 'Edited task', new={'fields': form.changed_data})
        return redirect('tasks:detail', pk=pk)
    return render(request, 'tasks/form.html', {'form': form, 'page_title': 'Edit task', 'button': 'Save changes'})


@login_required
@require_POST
@transaction.atomic
def update_status(request, pk):
    role = task_access(request.user)
    if role != 'intern':
        raise PermissionDenied
    task = get_object_or_404(Task.objects.select_for_update(), pk=pk, intern=request.user)
    form = ProgressForm(request.POST, request.FILES)
    if not form.is_valid():
        return render_detail(request, task, role, form)
    activity = form.save(commit=False)
    attachments = form.cleaned_data['attachments']
    previous = task.status
    if attachments or activity.status != previous or any((activity.remarks, activity.issues, activity.completion_notes)):
        task.status = activity.status
        if task.status in (Task.Status.IN_PROGRESS, Task.Status.COMPLETED) and not task.started_at:
            task.started_at = timezone.now()
        if task.status != previous:
            task.completed_at = timezone.now() if task.status == Task.Status.COMPLETED else None
        task.save(update_fields=('status', 'started_at', 'completed_at'))
        activity.task, activity.actor, activity.kind = task, request.user, TaskActivity.Kind.PROGRESS
        activity.save()
        for upload in attachments:
            TaskAttachment.objects.create(activity=activity, file=upload, filename=upload.name)
        audit(request.user, task, AuditEvent.Action.UPDATE, 'Recorded task progress',
              previous={'status': previous}, new={'status': task.status})
    return redirect('tasks:detail', pk=pk)


@login_required
@require_POST
@transaction.atomic
def feedback(request, pk):
    role = task_access(request.user)
    if role == 'intern':
        raise PermissionDenied
    task = get_object_or_404(visible_tasks(request.user, role), pk=pk)
    form = FeedbackForm(request.POST)
    if not form.is_valid():
        return render_detail(request, task, role, form)
    TaskActivity.objects.create(task=task, actor=request.user, kind=TaskActivity.Kind.FEEDBACK,
                                remarks=form.cleaned_data['remarks'])
    audit(request.user, task, AuditEvent.Action.UPDATE, 'Provided task feedback')
    return redirect('tasks:detail', pk=pk)


@login_required
@require_GET
def download_attachment(request, pk):
    tasks = visible_tasks(request.user, task_access(request.user))
    attachment = get_object_or_404(TaskAttachment, pk=pk, activity__task__in=tasks)
    try:
        stream = attachment.file.open('rb')
    except FileNotFoundError as exc:
        raise Http404 from exc
    response = FileResponse(stream, as_attachment=True, filename=attachment.filename,
                            content_type='application/octet-stream')
    response['Cache-Control'] = 'private, no-store'
    return response
