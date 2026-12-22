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


def task_activity(intern, day):
    """Describe the task progress an intern recorded on one day, one line per task."""
    lines = []
    for row in snapshot(intern, day, DailyReport.Kind.EOD):
        notes = [value for update in reversed(row['updates']) for value in update.values() if value]
        if notes or row['status'] == 'completed':
            lines.append(' · '.join([f"{row['title']} ({row['status_label']})", *notes]))
    return '\n'.join(lines)
