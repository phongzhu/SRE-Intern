from django.utils import timezone

from apps.tasks.selectors import daily_tasks

from ..models import DailyReport


def snapshot(intern, day, kind):
    result = []
    for task in daily_tasks(intern, day, kind).prefetch_related('activity'):
        updates = [
            {field: getattr(entry, field) for field in ('remarks', 'issues', 'completion_notes')}
            for entry in task.activity.all()
            if timezone.localtime(entry.created_at).date() == day and entry.kind == 'progress'
        ] if kind == DailyReport.Kind.EOD else []
        result.append({
            'id': task.pk, 'title': task.title, 'kind': task.get_kind_display(),
            'status': task.status, 'status_label': task.get_status_display(),
            'work_date': task.work_date.isoformat(), 'updates': updates,
        })
    return result

def weekly_accomplishments(intern, start, end):
    completed = {}
    reports = DailyReport.objects.filter(intern=intern, kind=DailyReport.Kind.EOD, date__range=(start, end))
    for report in reports.order_by('date'):
        for row in report.task_snapshot:
            if row['status'] == 'completed':
                completed[row['id']] = row
    return list(completed.values())
