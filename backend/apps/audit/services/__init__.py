from ..models import AuditEvent


def record_event(*, actor, module, action, description, target=None, previous=None,
                 new=None, outcome=AuditEvent.Outcome.SUCCESS):
    if actor is not None and actor.is_authenticated and actor.pk:
        groups = set(actor.groups.values_list('name', flat=True))
        if actor.is_superuser or 'Admin' in groups:
            role = AuditEvent.Role.ADMIN
        elif 'Mentor' in groups:
            role = AuditEvent.Role.MENTOR
        elif 'Intern' in groups:
            role = AuditEvent.Role.INTERN
        else:
            role = AuditEvent.Role.OTHER
        identifier = actor.get_username()
    else:
        actor = None
        role = AuditEvent.Role.UNKNOWN
        identifier = 'Unknown account'
    return AuditEvent.objects.create(
        actor=actor, actor_identifier=identifier, actor_role=role,
        action=action, module=module, description=description,
        target_type=target._meta.verbose_name if target is not None else '',
        target_id=str(target.pk) if target is not None else '',
        previous_values=previous or {}, new_values=new or {}, outcome=outcome,
    )
