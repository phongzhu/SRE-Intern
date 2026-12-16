from datetime import date
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Case, Count, F, Max, Min, Prefetch, Q, Value, When
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.notifications.models import Notification
from apps.notifications.context_processors import notification_bell
from apps.notifications.services.notifications import notify
from apps.scheduling.selectors import schedule_rows

from .forms import ActivityForm, AssignmentForm, CommentForm, ProgressForm, TaskFieldsForm
from .models import Task, TaskActivity, TaskAttachment, TaskType
from .selectors import assignable_interns, task_access, task_preview, visible_tasks

SUMMARY_LABELS = {'today': 'Today', 'pending': 'Pending', 'in_progress': 'In Progress',
        'completed': 'Completed', 'self_recorded': 'Self-recorded'}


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
    audit(user, task, AuditEvent.Action.CREATE, 'Recorded task' if self_recorded else 'Assigned task',
          new={'intern_id': task.intern_id, 'kind': task.kind, 'status': task.status})
    if not self_recorded:
        notify(users=[task.intern], title='New task assigned', message=task.title,
               source='Tasks', target_url=reverse('tasks:detail', args=[task.pk]))


@login_required
@require_GET
@never_cache
def alerts(request):
    user = request.user
    if task_access(user) != 'intern':
        raise PermissionDenied
    receipts = user.portal_notifications.filter(
        notification__source='Tasks', read_at__isnull=True,
    ).select_related('notification').order_by('-pk')[:5]
    data = {
        'user': str(user.pk),
        'alerts': [
            {'id': receipt.pk, 'title': receipt.notification.title,
             'message': receipt.notification.message, 'url': receipt.notification.target_url}
            for receipt in receipts
        ],
        'bell': render_to_string('notifications/partials/bell.html', notification_bell(request)),
    }
    if request.GET.get('dashboard') == '1':
        data['preview'] = render_to_string('tasks/preview.html', task_preview(user))
    return JsonResponse(data)


@login_required
@require_POST
@transaction.atomic
def manage_type(request, action='create'):
    if task_access(request.user) == 'intern':
        raise PermissionDenied
    current = None
    if action != 'create':
        current = TaskType.objects.select_for_update().filter(name=request.POST.get('original')).first()
        if not current:
            return JsonResponse({'error': 'Type unavailable. Refresh the page and try again.'}, status=409)
        if action == 'delete':
            if Task.objects.filter(kind=current.name).exists():
                return JsonResponse({'error': 'Change the type of assigned tasks before deleting this type.'}, status=409)
            current.delete()
            return JsonResponse({'deleted': True})
    name = ' '.join(request.POST.get('name', '').split())
    if not name or len(name) > 60 or '\x00' in name:
        return JsonResponse({'error': 'Enter a type name of up to 60 characters.'}, status=400)
    duplicates = TaskType.objects.filter(name__iexact=name)
    if current:
        duplicates = duplicates.exclude(pk=current.pk)
    if duplicates.exists():
        return JsonResponse({'error': 'This task type already exists.'}, status=400)
    try:
        with transaction.atomic():
            if current:
                Task.objects.filter(kind=current.name).update(kind=name)
                current.name = name
                current.save(update_fields=['name'])
            else:
                TaskType.objects.create(name=name)
    except IntegrityError:
        return JsonResponse({'error': 'This task type already exists.'}, status=400)
    return JsonResponse({'name': name}, status=200 if current else 201)


@login_required
@require_GET
def home(request):
    role = task_access(request.user)
    tasks = visible_tasks(request.user, role)
    today = timezone.localdate()
    # One group represents a task. Progress and attachments belong to each assignee.
    grouped = tasks.order_by().values('assignment_group').annotate(
        first_id=Min('pk'), low=Min('status'), high=Max('status'),
        active_today=Count('pk', filter=Q(start_date=today) | Q(start_date__lt=today, due_date__gte=today)),
        recorded=Count('pk', filter=Q(created_by_id=F('intern_id'))),
    ).annotate(group_status=Case(
        When(low=F('high'), then=F('low')), default=Value('in_progress'),
    ))
    totals = grouped.aggregate(
        today=Count('assignment_group', filter=Q(active_today__gt=0)),
        pending=Count('assignment_group', filter=Q(group_status=Task.Status.PENDING)),
        in_progress=Count('assignment_group', filter=Q(group_status=Task.Status.IN_PROGRESS)),
        completed=Count('assignment_group', filter=Q(group_status=Task.Status.COMPLETED)),
        self_recorded=Count('assignment_group', filter=Q(recorded__gt=0)),
    )
    query = request.GET.get('q', '').strip()[:160]
    if query:
        tasks = tasks.filter(Q(title__icontains=query) | Q(description__icontains=query))
    kinds = Task.kind_choices()
    kind = request.GET.get('kind')
    if kind in dict(kinds):
        tasks = tasks.filter(kind=kind)
    work_date = parse_date(request.GET.get('work_date'))
    if work_date:
        tasks = tasks.filter(work_date=work_date)
    interns = assignable_interns(request.user, role) if role != 'intern' else None
    intern = request.GET.get('intern', '')
    individual = interns is not None and intern.isascii() and intern.isdecimal() and len(intern) < 19
    status = request.GET.get('status')
    if individual:
        tasks = tasks.filter(intern_id=intern)
        if status in Task.Status.values:
            tasks = tasks.filter(status=status)
    else:
        if status in Task.Status.values:
            grouped = grouped.filter(group_status=status)
        tasks = tasks.filter(pk__in=grouped.values('first_id'))
    page = Paginator(tasks, 25).get_page(request.GET.get('page'))
    if role != 'intern':
        groups = {}
        for row in visible_tasks(request.user, role).filter(assignment_group__in=[t.assignment_group for t in page]):
            groups.setdefault(row.assignment_group, []).append(row)
        for task in page:
            task.assignees = groups.get(task.assignment_group, [task])
            if not individual and len(task.assignees) > 1:
                if len({row.status for row in task.assignees}) > 1:
                    task.status = Task.Status.IN_PROGRESS
                for item in task.subtasks:
                    item['done'] = all(any(sub['title'] == item['title'] and sub['done'] for sub in row.subtasks)
                                       for row in task.assignees)
    return render(request, 'tasks/home.html', {
        'role': role, 'page': page,
        'totals': [(SUMMARY_LABELS[key], count) for key, count in totals.items()],
        'statuses': Task.Status.choices, 'kinds': kinds,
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
                          initial={'work_date': timezone.localdate(), 'start_date': timezone.localdate()})
    availability = []
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        availability = schedule_rows(data['interns'], [data['start_date']])
        has_conflicts = any(not cells[0].is_working for _, cells in availability)
        if request.POST.get('intent') != 'preview' and (not has_conflicts or request.POST.get('confirm_unscheduled') == 'on'):
            with transaction.atomic():
                group = uuid4()
                for intern in data['interns']:
                    task = Task(intern=intern, assignment_group=group, **{key: value for key, value in data.items() if key != 'interns'})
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
    form = ActivityForm(request.POST if request.method == 'POST' else None, initial={'work_date': timezone.localdate(), 'start_date': timezone.localdate()})
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            task = form.save(commit=False)
            task.intern = request.user
            save_assignment(request.user, task, self_recorded=True)
        return redirect('tasks:detail', pk=task.pk)
    return render(request, 'tasks/form.html', {'form': form, 'page_title': 'Log task', 'button': 'Log task'})


@login_required
@require_GET
def detail(request, pk):
    role = task_access(request.user)
    task = get_object_or_404(visible_tasks(request.user, role), pk=pk)
    return render_detail(request, task, role)


def render_detail(request, task, role, form=None, update_id=None):
    replies = TaskActivity.objects.select_related('actor').order_by('created_at', 'pk')
    activity = task.activity.filter(parent=None).select_related('actor').prefetch_related(
        'attachments', Prefetch('replies', queryset=replies.filter(task=task)),
    )
    return render(request, 'tasks/detail.html', {
        'assignees': visible_tasks(request.user, role).filter(assignment_group=task.assignment_group),
        'task': task, 'role': role, 'activity': activity, 'update_id': update_id,
        'form': form or (ProgressForm(task=task, initial={'status': task.status}) if role == 'intern' else CommentForm()),
    })


@login_required
@require_http_methods(['GET', 'POST'])
@transaction.atomic
def edit(request, pk):
    role = task_access(request.user)
    if role == 'intern':
        raise PermissionDenied
    task = get_object_or_404(visible_tasks(request.user, role), pk=pk)
    interns = assignable_interns(request.user, role)
    siblings = Task.objects.filter(assignment_group=task.assignment_group)
    if role == 'mentor':
        siblings = siblings.filter(intern__mentor=request.user)
    copies = {row.intern_id: row for row in siblings.select_for_update(of=('self',)).order_by('pk')}
    if pk not in {row.pk for row in copies.values() if row.assigned}:
        raise Http404
    current = {key for key, row in copies.items() if row.assigned}
    available = set(interns.values_list('pk', flat=True))
    form = AssignmentForm(request.POST if request.method == 'POST' else None, instance=task,
                          interns=interns, initial={'interns': sorted(current & available)})
    availability = []
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        selected = {user.pk: user for user in data['interns']}
        added = selected.keys() - current
        check = data['interns'] if 'start_date' in form.changed_data else data['interns'].filter(pk__in=added)
        if check.exists():
            availability = schedule_rows(check, [data['start_date']])
        if any(not days[0].is_working for _, days in availability) and request.POST.get('confirm_unscheduled') != 'on':
            form.add_error(None, 'Confirm the schedule exception before saving.')
        else:
            for key in (current & available) - selected.keys():
                row = copies[key]
                row.assigned = False
                row.save(update_fields=['assigned'])
                audit(request.user, row, AuditEvent.Action.UPDATE, 'Removed task assignment')
            saved = []
            for key, intern in selected.items():
                row = copies.get(key)
                if row is None:
                    row = Task(intern=intern, assignment_group=task.assignment_group)
                done = {item['title'] for item in row.subtasks if item['done']}
                row.subtasks = [{'title': item['title'], 'done': item['title'] in done} for item in data['subtasks']]
                for field in TaskFieldsForm.Meta.fields:
                    if field != 'subtasks':
                        setattr(row, field, data[field])
                if not row.pk:
                    save_assignment(request.user, row)
                elif form.has_changed() or not row.assigned:
                    row.assigned = True
                    row.save()
                    TaskActivity.objects.create(task=row, actor=request.user, kind=TaskActivity.Kind.EDITED, status=row.status)
                    audit(request.user, row, AuditEvent.Action.UPDATE, 'Edited task', new={'fields': form.changed_data})
                    if key in added:
                        notify(users=[intern], title='New task assigned', message=row.title,
                               source='Tasks', target_url=reverse('tasks:detail', args=[row.pk]))
                saved.append(row.pk)
            messages.success(request, 'Task assignments updated.')
            return redirect('tasks:detail', pk=pk if pk in saved else saved[0])
    return render(request, 'tasks/form.html', {
        'can_delete': not Task.objects.filter(assignment_group=task.assignment_group, assigned=True).exclude(pk__in=[row.pk for row in copies.values()]).exists(),
        'form': form, 'page_title': 'Edit task', 'button': 'Save changes', 'availability': availability,
    })


@login_required
@require_POST
@transaction.atomic
def delete_task(request, pk):
    role = task_access(request.user)
    if role == 'intern':
        raise PermissionDenied
    task = get_object_or_404(visible_tasks(request.user, role), pk=pk)
    if request.POST.get('confirm') != str(pk):
        return redirect('tasks:edit', pk=pk)
    rows = list(Task.objects.select_for_update().filter(
        assignment_group=task.assignment_group, assigned=True,
    ).order_by('pk'))
    ids = [row.pk for row in rows]
    if pk not in ids:
        raise Http404
    if visible_tasks(request.user, role).filter(pk__in=ids).count() != len(ids):
        raise PermissionDenied
    Task.objects.filter(pk__in=ids).update(assigned=False)
    Notification.objects.filter(source='Tasks', target_url__in=[
        reverse('tasks:detail', args=[key]) for key in ids
    ]).update(target_url='', source='Archived tasks')
    audit(request.user, task, AuditEvent.Action.DELETE, 'Deleted task', previous={'assignment_ids': ids})
    messages.success(request, 'Task deleted.')
    return redirect('tasks:home')


@login_required
@require_POST
@transaction.atomic
def update_status(request, pk):
    role = task_access(request.user)
    if role != 'intern':
        raise PermissionDenied
    task = get_object_or_404(Task.objects.select_for_update(), pk=pk, intern=request.user, assigned=True)
    form = ProgressForm(request.POST, request.FILES, task=task)
    if not form.is_valid():
        return render_detail(request, task, role, form)
    activity = form.save(commit=False)
    attachments = form.cleaned_data['attachments']
    previous = task.status
    finished = set(form.cleaned_data.get('finished', []))
    checklist_changed = False
    for item in task.subtasks:
        checked = item['title'] in finished
        if checked != item['done']:
            checklist_changed = True
            item['done'] = checked
    if checklist_changed or attachments or activity.status != previous or any((activity.remarks, activity.issues, activity.completion_notes)):
        task.status = activity.status
        if task.status in (Task.Status.IN_PROGRESS, Task.Status.COMPLETED) and not task.started_at:
            task.started_at = timezone.now()
        if task.status != previous:
            task.completed_at = timezone.now() if task.status == Task.Status.COMPLETED else None
        task.save(update_fields=('status', 'started_at', 'completed_at', 'subtasks'))
        activity.task, activity.actor, activity.kind = task, request.user, TaskActivity.Kind.PROGRESS
        activity.save()
        for upload in attachments:
            TaskAttachment.objects.create(activity=activity, file=upload, filename=upload.name)
        audit(request.user, task, AuditEvent.Action.UPDATE, 'Recorded task progress',
              previous={'status': previous}, new={'status': task.status, 'finished_subtasks': task.finished_subtasks})
    return redirect('tasks:detail', pk=pk)


@login_required
@require_POST
@transaction.atomic
def comment(request, pk, update_id=None):
    role = task_access(request.user)
    if role == 'intern':
        raise PermissionDenied
    task = get_object_or_404(visible_tasks(request.user, role), pk=pk)
    parent = None
    if update_id is not None:
        parent = get_object_or_404(task.activity, pk=update_id, kind=TaskActivity.Kind.PROGRESS,
                                   actor_id=task.intern_id)
    form = CommentForm(request.POST)
    if not form.is_valid():
        return render_detail(request, task, role, form, update_id)
    entry = TaskActivity.objects.create(
        task=task, actor=request.user, kind=TaskActivity.Kind.COMMENT,
        parent=parent, remarks=form.cleaned_data['remarks'],
    )
    audit(request.user, task, AuditEvent.Action.UPDATE, 'Posted task comment',
          new={'comment_id': entry.pk, 'update_id': update_id})
    return redirect(reverse('tasks:detail', args=[pk]) + f'#activity-{entry.pk}')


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
