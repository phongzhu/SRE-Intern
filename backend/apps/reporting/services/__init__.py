from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.notifications.services.notifications import administrators, notify

from ..models import (
    Observation,
    ObservationReview,
    ObservationRevision,
    ReviewStatus,
    WeeklyReport,
    WeeklyReportReview,
    WeeklyReportRevision,
)


def _snapshot(instance, fields):
    result = {}
    for field in fields:
        value = getattr(instance, field)
        if hasattr(value, 'isoformat'):
            value = value.isoformat()
        elif hasattr(value, 'name'):
            value = value.name
        elif hasattr(value, 'as_tuple'):
            value = str(value)
        result[field] = value
    return result


OBSERVATION_FIELDS = ('observed_at', 'tool', 'service', 'cpu_percent', 'memory_percent', 'period_minutes', 'notes', 'evidence')
WEEKLY_FIELDS = ('week_start', 'week_end', 'tasks_accomplished', 'technical_findings', 'skills_gained', 'challenges', 'next_steps')


@transaction.atomic
def revise_observation(*, observation, intern, cleaned_data):
    current = Observation.objects.select_for_update().get(pk=observation.pk)
    if current.intern_id != intern.pk or current.status != ReviewStatus.REVISION:
        raise PermissionDenied('Only the intern may revise an observation returned for revision.')
    ObservationRevision.objects.create(
        observation=current,
        revision_number=current.revision_number,
        snapshot=_snapshot(current, OBSERVATION_FIELDS),
        feedback=current.feedback,
        status=current.status,
        submitted_at=current.updated_at,
    )
    for field in OBSERVATION_FIELDS:
        if field in cleaned_data and cleaned_data[field] is not None:
            setattr(current, field, cleaned_data[field])
    current.revision_number += 1
    current.status = ReviewStatus.PENDING
    current.feedback = ''
    current.reviewed_by = None
    current.reviewed_at = None
    current.save()
    return current


@transaction.atomic
def review_observation(*, observation, reviewer, action, feedback):
    current = Observation.objects.select_for_update().get(pk=observation.pk)
    if current.status == ReviewStatus.APPROVED:
        raise ValidationError('An approved observation cannot be reviewed again.')
    if action not in ('revision', 'approved'):
        raise ValidationError('Choose a valid review action.')
    if action == 'revision' and not feedback.strip():
        raise ValidationError('Feedback is required when requesting a revision.')
    current.status = ReviewStatus.REVISION if action == 'revision' else ReviewStatus.APPROVED
    current.feedback = feedback.strip()
    current.reviewed_by = reviewer
    current.reviewed_at = timezone.now()
    current.save(update_fields=('status', 'feedback', 'reviewed_by', 'reviewed_at', 'updated_at'))
    ObservationReview.objects.create(observation=current, reviewer=reviewer, action=action, feedback=feedback.strip())
    return current


@transaction.atomic
def revise_weekly_report(*, report, intern, cleaned_data):
    current = WeeklyReport.objects.select_for_update().get(pk=report.pk)
    if current.intern_id != intern.pk or current.status != ReviewStatus.REVISION:
        raise PermissionDenied('Only the report owner may revise a report returned for revision.')
    WeeklyReportRevision.objects.create(
        report=current,
        revision_number=current.revision_number,
        snapshot=_snapshot(current, WEEKLY_FIELDS),
        feedback=current.feedback,
        status=current.status,
        submitted_at=current.submitted_at,
    )
    for field in WEEKLY_FIELDS:
        if field in cleaned_data:
            setattr(current, field, cleaned_data[field])
    current.revision_number += 1
    current.status = ReviewStatus.PENDING
    current.feedback = ''
    current.reviewed_by = None
    current.reviewed_at = None
    current.submitted_at = timezone.now()
    current.save()
    return current


@transaction.atomic
def review_weekly_report(*, report, reviewer, action, feedback):
    current = WeeklyReport.objects.select_for_update().get(pk=report.pk)
    if current.status == ReviewStatus.APPROVED:
        raise ValidationError('An approved report cannot be reviewed again.')
    if action not in ('revision', 'approved'):
        raise ValidationError('Choose a valid review action.')
    if action == 'revision' and not feedback.strip():
        raise ValidationError('Feedback is required when requesting a revision.')
    current.status = ReviewStatus.REVISION if action == 'revision' else ReviewStatus.APPROVED
    current.feedback = feedback.strip()
    current.reviewed_by = reviewer
    current.reviewed_at = timezone.now()
    current.save(update_fields=('status', 'feedback', 'reviewed_by', 'reviewed_at', 'updated_at'))
    WeeklyReportReview.objects.create(report=current, reviewer=reviewer, action=action, feedback=feedback.strip())
    title = 'Weekly report approved' if action == 'approved' else 'Weekly report revision requested'
    notify(
        users=[current.intern], title=title,
        message=f'{title} for the week of {current.week_start:%b %d, %Y}.',
        source='Reports', target_url=reverse('reporting:weekly_detail', args=(current.pk,)),
    )
    return current


def notify_weekly_submission(report):
    name = report.intern.get_full_name() or report.intern.username
    notify(
        users=administrators(), title='Weekly report submitted',
        message=f'{name} submitted a weekly report for the week of {report.week_start:%b %d, %Y}.',
        source='Reports', target_url=reverse('reporting:weekly_detail', args=(report.pk,)),
    )
