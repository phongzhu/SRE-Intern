from django.db.models import Count, Q
from django.utils import timezone

from ..models import AuditEvent


def filter_events(data):
    events = AuditEvent.objects.all()
    if data.get('q'):
        query = data['q']
        events = events.filter(
            Q(actor_identifier__icontains=query) | Q(description__icontains=query)
            | Q(target_id__icontains=query) | Q(target_type__icontains=query)
        )
    for field in ('module', 'action', 'actor_role'):
        if data.get(field):
            events = events.filter(**{field: data[field]})
    if data.get('start'):
        events = events.filter(created_at__date__gte=data['start'])
    if data.get('end'):
        events = events.filter(created_at__date__lte=data['end'])
    return events


def summary():
    return AuditEvent.objects.aggregate(
        total=Count('pk'),
        today=Count('pk', filter=Q(created_at__date=timezone.localdate())),
        admin=Count('pk', filter=Q(actor_role=AuditEvent.Role.ADMIN, outcome=AuditEvent.Outcome.SUCCESS)
                    & ~Q(module=AuditEvent.Module.AUTH)),
        failed=Count('pk', filter=Q(action=AuditEvent.Action.LOGIN_FAILED)),
    )


def change_rows(event):
    for field in dict.fromkeys((*event.previous_values, *event.new_values)):
        yield (field.replace('_', ' ').capitalize(),
               event.previous_values.get(field), event.new_values.get(field))
