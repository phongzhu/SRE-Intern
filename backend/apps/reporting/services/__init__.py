from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import (
    Observation,
    ObservationReview,
    ObservationRevision,
    ReviewStatus,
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
