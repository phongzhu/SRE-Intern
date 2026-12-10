from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.common.permissions import is_portal_admin
from apps.notifications.services.notifications import active_interns, notify
from ..forms import AssignmentForm, EndpointForm, EnvironmentForm, ExerciseForm, StatusForm
from ..models import Assignment, Environment, EnvironmentStatusHistory, SandboxActivity, ServiceEndpoint
from ..permissions import is_intern, require_admin
from ..selectors import active_assignments, assigned_environment_queryset, environment_queryset, overview_metrics, visible_exercises
from ..services import assign_intern, end_assignment, notify_environment_status, update_environment_status

@login_required
@transaction.atomic
def home(request):
    admin = is_portal_admin(request.user)
    intern = is_intern(request.user)
    if not admin and not intern:
        raise PermissionDenied
    tab = request.GET.get('tab', 'overview')
    if tab not in {'overview', 'environments', 'assignments', 'exercises'}:
        tab = 'overview'
    if request.method == 'POST':
        require_admin(request.user)
        action = request.POST.get('action')
        if action == 'environment':
            instance = get_object_or_404(Environment, pk=request.POST.get('pk')) if request.POST.get('pk') else None
            previous_status = instance.status if instance else None
            form = EnvironmentForm(request.POST, instance=instance)
            if form.is_valid():
                environment = form.save(commit=False)
                environment.verified_by = request.user
                environment.created_by = environment.created_by or request.user
                if not environment.last_verified:
                    environment.last_verified = timezone.localdate()
                environment.save()
                if previous_status and previous_status != environment.status:
                    EnvironmentStatusHistory.objects.create(environment=environment, old_status=previous_status, new_status=environment.status, changed_by=request.user, note='Updated while editing environment')
                    notify_environment_status(environment)
                SandboxActivity.objects.create(environment=environment, actor=request.user, description=f'Environment {environment.name} saved')
                messages.success(request, 'Environment saved.')
                return redirect(f"{reverse('sandbox:home')}?tab=environments")
            tab = 'environments'
        elif action == 'endpoint':
            environment = get_object_or_404(Environment, pk=request.POST.get('environment'), is_archived=False)
            endpoint_instance = get_object_or_404(ServiceEndpoint, pk=request.POST.get('pk'), environment=environment) if request.POST.get('pk') else None
            form = EndpointForm(request.POST, instance=endpoint_instance)
            if form.is_valid():
                endpoint = form.save(commit=False)
                endpoint.environment = environment
                endpoint.save()
                SandboxActivity.objects.create(environment=environment, actor=request.user, description=f'Service {endpoint.name} saved for {environment.name}')
                messages.success(request, 'Service endpoint added.')
                return redirect(f"{reverse('sandbox:environment_detail', args=(environment.pk,))}")
            tab = 'environments'
        elif action == 'delete_endpoint':
            environment = get_object_or_404(Environment, pk=request.POST.get('environment'), is_archived=False)
            endpoint = get_object_or_404(ServiceEndpoint, pk=request.POST.get('pk'), environment=environment)
            endpoint_name = endpoint.name
            endpoint.delete()
            SandboxActivity.objects.create(environment=environment, actor=request.user, description=f'Service {endpoint_name} removed from {environment.name}')
            messages.success(request, 'Service endpoint removed.')
            return redirect(reverse('sandbox:environment_detail', args=(environment.pk,)))
        elif action == 'assignment':
            form = AssignmentForm(request.POST)
            if form.is_valid():
                assign_intern(assignment=form.save(commit=False), administrator=request.user, notify=form.cleaned_data['notify_intern'])
                messages.success(request, 'Intern assigned to the environment.')
                return redirect(f"{reverse('sandbox:home')}?tab=assignments")
            tab = 'assignments'
        elif action == 'exercise':
            exercise_instance = get_object_or_404(visible_exercises(request.user, administrator=True), pk=request.POST.get('pk')) if request.POST.get('pk') else None
            already_published = exercise_instance and exercise_instance.is_published
            form = ExerciseForm(request.POST, instance=exercise_instance)
            if form.is_valid():
                exercise = form.save(commit=False)
                exercise.created_by = request.user
                exercise.save()
                form.save_m2m()
                if exercise.is_published and not already_published:
                    audience = active_interns()
                    if exercise.environments.exists():
                        audience = audience.filter(
                            sandbox_assignments__environment__in=exercise.environments.all(),
                            sandbox_assignments__end_date__isnull=True,
                        )
                    notify(
                        users=audience, title='New sandbox exercise published', message=exercise.title,
                        source='Sandbox', target_url=f"{reverse('sandbox:home')}?tab=exercises",
                    )
                SandboxActivity.objects.create(actor=request.user, description=f'Exercise {exercise.title} published' if exercise.is_published else f'Exercise {exercise.title} saved as draft')
                messages.success(request, 'Exercise saved.')
                return redirect(f"{reverse('sandbox:home')}?tab=exercises")
            tab = 'exercises'
        elif action == 'archive_exercise':
            exercise = get_object_or_404(visible_exercises(request.user, administrator=True), pk=request.POST.get('pk'))
            exercise.is_archived = True
            exercise.save(update_fields=('is_archived', 'updated_at'))
            SandboxActivity.objects.create(actor=request.user, description=f'Exercise {exercise.title} archived')
            messages.success(request, 'Exercise archived.')
            return redirect(f"{reverse('sandbox:home')}?tab=exercises")
        elif action == 'end_assignment':
            assignment = get_object_or_404(Assignment, pk=request.POST.get('pk'), end_date__isnull=True)
            end_assignment(assignment=assignment, administrator=request.user, reason=request.POST.get('reason', '').strip())
            messages.success(request, 'Assignment ended and kept in history.')
            return redirect(f"{reverse('sandbox:home')}?tab=assignments")
        elif action == 'status':
            environment = get_object_or_404(Environment, pk=request.POST.get('pk'), is_archived=False)
            form = StatusForm(request.POST)
            if form.is_valid():
                update_environment_status(environment=environment, status=form.cleaned_data['status'], administrator=request.user, note=form.cleaned_data['note'])
                messages.success(request, 'Environment status updated.')
                return redirect(reverse('sandbox:environment_detail', args=(environment.pk,)))
            return redirect(reverse('sandbox:environment_detail', args=(environment.pk,)))
        else:
            raise PermissionDenied
    else:
        form = None

    environments = environment_queryset()
    assignments = active_assignments()
    exercises = visible_exercises(request.user, administrator=admin)
    context = {
        'active_tab': tab,
        'is_admin': admin,
        'environments': environments,
        'assignments': assignments if admin else assignments.filter(intern=request.user),
        'exercises': exercises,
        'exercise_edit_rows': [(exercise, ExerciseForm(instance=exercise, auto_id=f'id_exercise_{exercise.pk}_%s')) for exercise in exercises] if admin and tab == 'exercises' else [],
        'assigned_environments': assigned_environment_queryset(request.user),
        'environment_form': form if tab == 'environments' and isinstance(form, EnvironmentForm) else EnvironmentForm(),
        'endpoint_form': form if tab == 'environments' and isinstance(form, EndpointForm) else EndpointForm(),
        'assignment_form': form if tab == 'assignments' and isinstance(form, AssignmentForm) else AssignmentForm(),
        'exercise_form': form if tab == 'exercises' and isinstance(form, ExerciseForm) else ExerciseForm(),
    }
    if admin and tab == 'overview':
        context.update(overview_metrics())
    return render(request, 'sandbox/home.html', context)


@login_required
def environment_detail(request, pk):
    admin = is_portal_admin(request.user)
    environment = get_object_or_404(Environment.objects.prefetch_related('endpoints', 'assignments__intern', 'exercises', 'status_history__changed_by'), pk=pk, is_archived=False)
    if not admin and not environment.assignments.filter(intern=request.user, end_date__isnull=True).exists():
        raise PermissionDenied
    endpoint_edit_rows = [(endpoint, EndpointForm(instance=endpoint, auto_id=f'id_endpoint_{endpoint.pk}_%s')) for endpoint in environment.endpoints.all()]
    return render(request, 'sandbox/detail.html', {
        'environment': environment,
        'is_admin': admin,
        'active_assignments': environment.assignments.filter(end_date__isnull=True).select_related('intern'),
        'assignment_history': environment.assignments.select_related('intern', 'assigned_by', 'ended_by'),
        'endpoint_form': EndpointForm(auto_id='id_new_endpoint_%s'),
        'status_form': StatusForm(initial={'status': environment.status}, auto_id='id_update_%s'),
        'edit_form': EnvironmentForm(instance=environment),
        'endpoint_edit_rows': endpoint_edit_rows,
    })


@login_required
def archive_environment(request, pk):
    require_admin(request.user)
    environment = get_object_or_404(Environment, pk=pk, is_archived=False)
    if request.method == 'POST':
        for assignment in Assignment.objects.select_for_update().filter(environment=environment, end_date__isnull=True):
            assignment.end_date = timezone.localdate()
            assignment.ended_by = request.user
            assignment.save(update_fields=('end_date', 'ended_by'))
        environment.is_archived = True
        environment.save(update_fields=('is_archived', 'updated_at'))
        SandboxActivity.objects.create(environment=environment, actor=request.user, description=f'{environment.name} archived')
        messages.success(request, 'Environment archived. Its assignments and history were retained.')
    return redirect(f"{reverse('sandbox:home')}?tab=environments")
