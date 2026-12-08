from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Exists, OuterRef, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from ..models import Observation, WeeklyReport

User = get_user_model()


def intern_queryset():
    return User.objects.filter(is_active=True, groups__name='Intern').distinct()


def observation_queryset(*, administrator, user=None):
    queryset = Observation.objects.select_related('intern', 'reviewed_by', 'environment')
    return queryset if administrator else queryset.filter(intern=user)


def filter_observations(queryset, *, query='', intern_id='', service='', status='', start_date=None, end_date=None):
    if query:
        queryset = queryset.filter(Q(service__icontains=query) | Q(tool__icontains=query) | Q(environment__name__icontains=query) | Q(notes__icontains=query) | Q(intern__first_name__icontains=query) | Q(intern__last_name__icontains=query) | Q(intern__username__icontains=query))
    if intern_id:
        queryset = queryset.filter(intern_id=intern_id)
    if service:
        queryset = queryset.filter(service__icontains=service)
    if status in ('pending', 'revision', 'approved'):
        queryset = queryset.filter(status=status)
    if start_date:
        queryset = queryset.filter(observed_at__date__gte=start_date)
    if end_date:
        queryset = queryset.filter(observed_at__date__lte=end_date)
    return queryset


def weekly_report_queryset(*, administrator, user=None):
    queryset = WeeklyReport.objects.select_related('intern', 'reviewed_by')
    return queryset if administrator else queryset.filter(intern=user)


def filter_weekly_reports(queryset, *, query='', status='', week_start=None):
    if query:
        queryset = queryset.filter(Q(intern__first_name__icontains=query) | Q(intern__last_name__icontains=query) | Q(intern__username__icontains=query))
    if status in ('pending', 'revision', 'approved'):
        queryset = queryset.filter(status=status)
    if week_start:
        queryset = queryset.filter(week_start=week_start)
    return queryset


def overview_metrics():
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    interns = intern_queryset()
    expected = interns.count()
    current_reports = WeeklyReport.objects.filter(week_start=week_start)
    submitted_ids = current_reports.values_list('intern_id', flat=True)
    submitted = interns.filter(pk__in=submitted_ids).count()
    week_observations = Observation.objects.filter(observed_at__date__range=(week_start, week_end))
    pending = WeeklyReport.objects.filter(status='pending').count() + Observation.objects.filter(status='pending').count()
    approved = WeeklyReport.objects.filter(week_start=week_start, status='approved').count()
    grouped_daily = {
        row['day']: row['count']
        for row in week_observations.annotate(day=TruncDate('observed_at')).values('day').annotate(count=Count('pk'))
    }
    daily_counts = []
    for offset in range(5):
        day = week_start + timedelta(days=offset)
        daily_counts.append({'label': day.strftime('%a'), 'count': grouped_daily.get(day, 0)})
    recent = WeeklyReport.objects.select_related('intern').order_by('-submitted_at')[:5]
    missing = interns.exclude(pk__in=submitted_ids)
    return {
        'today': today, 'week_start': week_start, 'week_end': week_end,
        'expected_reports': expected, 'submitted_reports': submitted,
        'missing_count': max(expected - submitted, 0),
        'submission_percent': round(submitted * 100 / expected) if expected else 0,
        'observation_count': week_observations.count(), 'pending_count': pending,
        'approved_count': approved, 'daily_observations': daily_counts,
        'daily_max_count': max((row['count'] for row in daily_counts), default=0),
        'recent_reports': recent, 'missing_interns': missing[:8],
        'normal_count': week_observations.filter(condition='normal').count(),
        'caution_count': week_observations.filter(condition='caution').count(),
        'critical_count': week_observations.filter(condition='critical').count(),
    }


def export_dataset(*, report_type, intern=None, start_date=None, end_date=None):
    if report_type == 'observations':
        rows = Observation.objects.select_related('intern', 'reviewed_by').all()
        if intern:
            rows = rows.filter(intern=intern)
        if start_date:
            rows = rows.filter(observed_at__date__gte=start_date)
        if end_date:
            rows = rows.filter(observed_at__date__lte=end_date)
        return rows.order_by('-observed_at')
    if report_type == 'weekly':
        rows = WeeklyReport.objects.select_related('intern', 'reviewed_by').all()
        if intern:
            rows = rows.filter(intern=intern)
        if start_date:
            rows = rows.filter(week_start__gte=start_date)
        if end_date:
            rows = rows.filter(week_end__lte=end_date)
        return rows.order_by('-week_start', 'intern__last_name', 'intern__first_name')
    reports = WeeklyReport.objects.filter(intern_id=OuterRef('pk'))
    if start_date:
        reports = reports.filter(week_start__gte=start_date)
    if end_date:
        reports = reports.filter(week_end__lte=end_date)
    interns = intern_queryset().order_by('last_name', 'first_name', 'username').annotate(has_report=Exists(reports))
    return interns.filter(pk=intern.pk) if intern else interns


def observation_utilization_chart(queryset):
    return queryset.values('service', 'period_minutes').annotate(
        average_cpu=Avg('cpu_percent'),
        average_memory=Avg('memory_percent'),
        record_count=Count('pk'),
    ).order_by('service', 'period_minutes')
