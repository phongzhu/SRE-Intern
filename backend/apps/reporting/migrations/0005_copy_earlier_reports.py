"""Copy weekly and daily reports from the earlier tables so they appear on the Reports pages.

The earlier tables are left as they are.
"""
from django.db import migrations

STATUS = {'pending': 'submitted', 'revision': 'needs_revision', 'approved': 'approved'}
REVIEW_LABEL = {'revision': 'Needs Revision', 'approved': 'Approved'}


def weekly_content(source):
    learned = [source.get('technical_findings'), source.get('skills_gained')]
    return {
        'number': '', 'experience': '\n\n'.join(filter(None, learned)),
        'activities': source.get('tasks_accomplished') or '', 'pending': source.get('next_steps') or '',
        'problems': source.get('challenges') or '', 'artifacts': '', 'files': [],
    }


def copy_weekly(apps):
    Report, Event = apps.get_model('reporting', 'Report'), apps.get_model('reporting', 'ReportEvent')
    fields = ('tasks_accomplished', 'technical_findings', 'skills_gained', 'challenges', 'next_steps')
    for old in apps.get_model('reporting', 'WeeklyReport').objects.order_by('pk'):
        content = weekly_content({field: getattr(old, field) for field in fields})
        report = Report.objects.create(
            owner_id=old.intern_id, kind='weekly', status=STATUS[old.status], start=old.week_start, end=old.week_end,
            period=old.week_start, content=content, submitted_at=old.submitted_at, created_at=old.submitted_at,
            updated_at=old.updated_at,
        )
        events = [
            Event(report=report, actor_id=old.intern_id, role='Intern', created_at=item.submitted_at,
                  label='Submitted' if item.revision_number == 1 else 'Resubmitted',
                  snapshot={**weekly_content(item.snapshot), 'start': item.snapshot.get('week_start') or str(old.week_start),
                            'end': item.snapshot.get('week_end') or str(old.week_end)})
            for item in old.revisions.all()
        ]
        events.append(Event(
            report=report, actor_id=old.intern_id, role='Intern', created_at=old.submitted_at,
            label='Submitted' if old.revision_number == 1 else 'Resubmitted',
            snapshot={**content, 'start': str(old.week_start), 'end': str(old.week_end)},
        ))
        events.extend(
            Event(report=report, actor_id=item.reviewer_id, role='Admin', label=REVIEW_LABEL[item.action],
                  feedback=item.feedback, created_at=item.created_at)
            for item in old.review_events.all()
        )
        Event.objects.bulk_create(events)


def daily_text(item):
    lines = ['Start of day' if item.kind == 'sod' else 'End of day']
    for task in item.task_snapshot:
        lines.append(f"- {task['title']} ({task['status_label']})")
        lines.extend(f'  {value}' for update in task.get('updates', []) for value in update.values() if value)
    if item.notes:
        lines.append(item.notes)
    return '\n'.join(lines)


def copy_daily(apps):
    Report, Event = apps.get_model('reporting', 'Report'), apps.get_model('reporting', 'ReportEvent')
    days = {}
    for old in apps.get_model('reporting', 'DailyReport').objects.order_by('date', 'submitted_at', 'pk'):
        days.setdefault((old.intern_id, old.date), []).append(old)
    for (intern_id, date), items in days.items():
        content = {
            'number': '', 'shift': '', 'hours': '', 'task': '', 'activities': '\n\n'.join(map(daily_text, items)),
            'problems': '\n'.join(item.issues for item in items if item.issues), 'files': [],
        }
        sent = items[-1].submitted_at
        report = Report.objects.create(
            owner_id=intern_id, kind='daily', status='submitted', start=date, end=date, period=date, content=content,
            submitted_at=sent, created_at=items[0].submitted_at, updated_at=sent,
        )
        Event.objects.create(report=report, actor_id=intern_id, role='Intern', label='Submitted', created_at=sent,
                             snapshot={**content, 'start': str(date), 'end': str(date)})


def copy_reports(apps, schema_editor):
    copy_weekly(apps)
    copy_daily(apps)


class Migration(migrations.Migration):
    dependencies = [('reporting', '0004_reports')]
    operations = [migrations.RunPython(copy_reports, migrations.RunPython.noop)]
