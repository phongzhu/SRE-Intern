from django.db.models import Count, Q

from ..models import Assignment, Environment, Exercise, SandboxActivity


def environment_queryset(*, include_archived=False):
    queryset = Environment.objects.prefetch_related('endpoints', 'assignments__intern').annotate(
        active_assignment_count=Count('assignments', filter=Q(assignments__end_date__isnull=True), distinct=True),
    )
    return queryset if include_archived else queryset.filter(is_archived=False)


def assigned_environment_queryset(user):
    return environment_queryset().filter(assignments__intern=user, assignments__end_date__isnull=True).distinct()


def active_assignments():
    return Assignment.objects.filter(end_date__isnull=True).select_related('intern', 'environment', 'assigned_by')


def visible_exercises(user, administrator=False):
    queryset = Exercise.objects.filter(is_archived=False).select_related('resource').prefetch_related('environments')
    return queryset if administrator else queryset.filter(is_published=True).filter(Q(environments__isnull=True) | Q(environments__assignments__intern=user, environments__assignments__end_date__isnull=True)).distinct()


def overview_metrics():
    environments = environment_queryset()
    total = environments.count()
    assigned = environments.filter(active_assignment_count__gt=0).count()
    return {
        'total_environments': total,
        'available_environments': environments.filter(status='available').count(),
        'unassigned_available_environments': environments.filter(status='available', active_assignment_count=0).count(),
        'assigned_environments': assigned,
        'maintenance_environments': environments.filter(status='maintenance').count(),
        'allocation_percent': round(assigned * 100 / total) if total else 0,
        'environments': environments,
        'recent_activity': SandboxActivity.objects.select_related('actor', 'environment')[:8],
        'recent_status': Environment.objects.filter(status_history__isnull=False).order_by('-status_history__created_at').distinct()[:5],
    }
