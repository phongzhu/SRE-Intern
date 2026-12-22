from functools import partial

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.notifications.services.notifications import administrators, notify
from apps.scheduling.selectors import UNCONFIGURED, schedule_rows

from ..forms.reports import monday
from ..models import Report, ReportEvent, ReportFile
from ..selectors.reports import display_name, file_ids

Status = Report.Status
EDITABLE = (Status.DRAFT, Status.NEEDS_REVISION)
PENDING = (Status.SUBMITTED, Status.UNDER_REVIEW)
STALE = 'This report changed since you opened it. Reload the page and try again.'


def report_url(report):
    return f"{reverse('reporting:home')}#view/{report.pk}"


def is_day_off(intern, day):
    """Whether the schedule says the intern is not working. Unconfigured days count as working."""
    cell = schedule_rows([intern], [day])[0][1][0]
    return not cell.is_working and cell.availability != UNCONFIGURED


def _period(kind, start):
    return {Report.Kind.DAILY: start, Report.Kind.WEEKLY: monday(start)}.get(kind)


def _remove_unused_files(report):
    used = file_ids(report, report.events.exclude(snapshot=None), include_revision=True)
    for item in report.files.exclude(pk__in=used):
        transaction.on_commit(partial(item.file.storage.delete, item.file.name), robust=True)
        item.delete()


@transaction.atomic
def save_report(*, intern, kind, form, draft, uploads, keep, report=None, version=None):
    """Create or update an intern's report. `form` must already be valid."""
    start, end = form.cleaned_data['start'], form.cleaned_data['end']
    now = timezone.now()
    if report is None:
        report = Report(owner=intern, kind=kind, created_at=now)
    else:
        report = Report.objects.select_for_update().get(pk=report.pk)
        if report.owner_id != intern.pk or report.status not in EDITABLE:
            raise PermissionDenied('Only the author may change a draft or a returned report.')
        if version != report.version:
            raise ValidationError(STALE)
        report.version += 1
    returned = report.status == Status.NEEDS_REVISION
    if returned and kind == Report.Kind.WEEKLY and monday(start) != report.period:
        raise ValidationError('This WAR belongs to a different reporting week.')
    if not draft and kind == Report.Kind.DAILY and is_day_off(intern, start):
        raise ValidationError('No daily report is expected on this date. Your schedule marks it as a day off.')

    content = form.content()
    report.updated_at = now
    if draft and returned:
        # Reviewers keep the version they returned until the intern resubmits.
        report.revision = {}
    else:
        report.start, report.end, report.period = start, end, _period(kind, start)
        report.revision = None
        if not draft:
            report.status = Status.SUBMITTED
            report.submitted_at = now
    try:
        with transaction.atomic():
            report.save()
    except IntegrityError as error:
        raise ValidationError(
            'You already have a report for this week. Open it from Weekly Reports.' if kind == Report.Kind.WEEKLY
            else 'You already have a report for this date. Open it from Daily Reports.'
        ) from error

    added = [ReportFile.objects.create(report=report, file=item, name=item.name).pk for item in uploads]
    content['files'] = [*keep, *added]
    if draft and returned:
        report.revision = {**content, 'start': start.isoformat(), 'end': end.isoformat()}
    else:
        report.content = content
    report.save(update_fields=('content', 'revision'))
    if not draft:
        ReportEvent.objects.create(
            report=report, actor=intern, role='Intern', label='Resubmitted' if returned else 'Submitted',
            snapshot={**content, 'start': start.isoformat(), 'end': end.isoformat()}, created_at=now,
        )
        record_event(actor=intern, module=AuditEvent.Module.REPORTS, action=AuditEvent.Action.SUBMIT,
                     description=f'Submitted {report.get_kind_display().lower()}', target=report,
                     new={'status': report.status, 'start': start.isoformat(), 'end': end.isoformat()})
        if kind != Report.Kind.DAILY:
            notify(
                users=User.objects.filter(Q(pk__in=administrators().values('pk')) | Q(pk=intern.mentor_id, is_active=True)),
                title=f'{report.get_kind_display()} submitted',
                message=f'{display_name(intern)} submitted {report.title} for review.',
                source='Reports', target_url=report_url(report),
            )
    _remove_unused_files(report)
    return report


REVIEW = {
    'start': (Status.UNDER_REVIEW, 'Under Review'),
    'revise': (Status.NEEDS_REVISION, 'Needs Revision'),
    'approve': (Status.APPROVED, 'Approved'),
    'feedback': (None, 'Feedback'),
}


@transaction.atomic
def review_report(*, report, reviewer, role, action, feedback, version):
    report = Report.objects.select_for_update().get(pk=report.pk)
    feedback = feedback.strip()
    if action not in REVIEW:
        raise ValidationError('Choose a valid review action.')
    if version != report.version:
        raise ValidationError(STALE)
    daily = report.kind == Report.Kind.DAILY
    if (daily and action != 'feedback') or report.status not in PENDING or (
        action == 'start' and report.status != Status.SUBMITTED
    ):
        raise ValidationError('This report is not waiting for that action.')
    if action in ('revise', 'feedback') and not feedback:
        raise ValidationError('Add feedback for the intern first.')
    if len(feedback) > 2000:
        raise ValidationError('Keep feedback within 2,000 characters.')
    status, label = REVIEW[action]
    previous = report.status
    report.status = status or previous
    report.version += 1
    report.updated_at = timezone.now()
    report.save(update_fields=('status', 'version', 'updated_at'))
    ReportEvent.objects.create(report=report, actor=reviewer, role=role, label=label, feedback=feedback,
                               created_at=report.updated_at)
    record_event(actor=reviewer, module=AuditEvent.Module.REPORTS, action=AuditEvent.Action.REVIEW,
                 description=f'Reviewed {report.get_kind_display().lower()}', target=report,
                 previous={'status': previous}, new={'status': report.status, 'feedback': bool(feedback)})
    if action != 'start':
        title = {'revise': 'Report revision requested', 'approve': 'Report approved', 'feedback': 'New report feedback'}[action]
        notify(users=[report.owner], title=title, message=report.title, source='Reports', target_url=report_url(report))
    return report
