from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.roles import ADMIN, INTERN

from ..models import Report


def report_people(user, role):
    """Interns whose reports this person works with."""
    if role == INTERN:
        return User.objects.filter(pk=user.pk)
    interns = User.objects.filter(groups__name=INTERN, is_active=True, is_superuser=False).exclude(groups__name=ADMIN)
    if role != ADMIN:
        interns = interns.filter(mentor=user)
    return interns.order_by('first_name', 'last_name', 'username')


def visible_reports(user, role):
    """Drafts stay private to their author. Mentors see their own interns only."""
    reports = Report.objects.select_related('owner')
    if role == INTERN:
        return reports.filter(owner=user)
    reports = reports.exclude(status=Report.Status.DRAFT)
    return reports if role == ADMIN else reports.filter(owner__mentor=user)


def display_name(user):
    return user.get_full_name() or user.username


def local_day(moment):
    return timezone.localtime(moment).date().isoformat()


def file_ids(report, events, *, include_revision):
    """Files referenced by any version of the report that the reader may open."""
    versions = [report.content, *(event.snapshot for event in events if event.snapshot)]
    if include_revision and report.revision:
        versions.append(report.revision)
    return {pk for version in versions for pk in version.get('files', [])}


def _fields(report, content, names):
    return {
        'id': str(report.pk), 'owner': str(report.owner_id), 'type': report.kind,
        'start': report.start.isoformat(), 'end': report.end.isoformat(), **content,
        'files': [{'id': pk, 'name': names[pk]} for pk in content.get('files', []) if pk in names],
    }


def serialize_report(report, *, names=None):
    names = {item.pk: item.name for item in report.files.all()} if names is None else names
    return {
        **_fields(report, report.content, names), 'status': report.get_status_display(),
        'updated': local_day(report.updated_at), 'stamp': report.updated_at.isoformat(), 'version': report.version,
    }


def _event(event):
    actor = display_name(event.actor) if event.actor else 'Removed account'
    return {
        'date': local_day(event.created_at), 'by': f'{actor} · {event.role}' if event.role else actor,
        'status': event.label, 'feedback': event.feedback,
    }


def serialize_detail(report, *, include_revision):
    names = {item.pk: item.name for item in report.files.all()}
    events = list(report.events.select_related('actor'))
    data = serialize_report(report, names=names)
    data['name'] = display_name(report.owner)
    data['history'] = [
        {**_event(event), 'snapshot': _fields(report, event.snapshot, names) if event.snapshot else None}
        for event in events
    ]
    if include_revision and report.revision:
        data['revision'] = _fields(report, report.revision, names)
    return data


def recent_feedback(user):
    """The latest notes an intern has received, for the overview."""
    from ..models import ReportEvent

    events = ReportEvent.objects.filter(report__owner=user).exclude(feedback='').select_related('actor').order_by('-created_at', '-pk')
    return [{**_event(event), 'report': str(event.report_id)} for event in events[:20]]
