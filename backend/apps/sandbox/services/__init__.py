from django.db import transaction
from django.utils import timezone
from django.urls import reverse

from apps.notifications.models import Notification
from ..models import Assignment, Environment, EnvironmentStatusHistory, SandboxActivity


@transaction.atomic
def assign_intern(*, assignment, administrator, notify=True):
    assignment.assigned_by = administrator
    assignment.save()
    SandboxActivity.objects.create(environment=assignment.environment, actor=administrator, description=f'{assignment.environment.name} assigned to {assignment.intern.get_full_name() or assignment.intern.username}')
    if notify:
        Notification.objects.create(
            recipient=assignment.intern,
            title='Sandbox environment assigned',
            message=f'You have been assigned to {assignment.environment.name}. Review the environment access instructions before connecting.',
            target_url=reverse('sandbox:environment_detail', args=(assignment.environment_id,)),
        )
    return assignment


@transaction.atomic
def end_assignment(*, assignment, administrator, reason=''):
    assignment.end_date = timezone.localdate()
    assignment.ended_by = administrator
    if reason:
        assignment.notes = '\n'.join(filter(None, (assignment.notes, f'Ended: {reason}')))
    assignment.save(update_fields=('end_date', 'ended_by', 'notes'))
    SandboxActivity.objects.create(environment=assignment.environment, actor=administrator, description=f'Assignment ended for {assignment.intern.get_full_name() or assignment.intern.username} in {assignment.environment.name}')
    return assignment


@transaction.atomic
def update_environment_status(*, environment, status, administrator, note=''):
    old_status = environment.status
    environment.status = status
    environment.last_verified = timezone.localdate()
    environment.verified_by = administrator
    environment.save(update_fields=('status', 'last_verified', 'verified_by', 'updated_at'))
    EnvironmentStatusHistory.objects.create(environment=environment, old_status=old_status, new_status=status, changed_by=administrator, note=note)
    SandboxActivity.objects.create(environment=environment, actor=administrator, description=f'{environment.name} status changed to {environment.get_status_display()}')
    return environment
