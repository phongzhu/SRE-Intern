from django.contrib.auth import get_user_model, user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_save
from django.dispatch import receiver

from .middleware import current_request
from .models import AuditEvent
from .services import record_event

User = get_user_model()
Action = AuditEvent.Action
Module = AuditEvent.Module

# Only these structured values may be stored. The fields in the third column
# can trigger an event but their contents never enter the audit record.
TRACKED_MODELS = {
    'accounts.user': (Module.USERS, ('username', 'is_active', 'is_staff', 'is_superuser', 'mentor_id'),
                      ('first_name', 'last_name', 'middle_name', 'suffix', 'email', 'avatar', 'company_logo', 'website_name', 'website_tagline')),
    'resources.resource': (Module.RESOURCES, ('kind', 'is_published'),
                           ('title', 'description', 'guide', 'document', 'link', 'resource_type')),
    'reporting.observation': (Module.OBSERVATIONS, ('intern_id', 'environment_id', 'status', 'revision_number', 'condition'),
                              ('tool', 'service', 'notes', 'evidence', 'feedback', 'observed_at', 'cpu_percent', 'memory_percent', 'period_minutes')),
    'reporting.weeklyreport': (Module.REPORTS, ('intern_id', 'week_start', 'week_end', 'status', 'revision_number'),
                               ('tasks_accomplished', 'technical_findings', 'skills_gained', 'challenges', 'next_steps', 'feedback')),
    'sandbox.assignment': (Module.SANDBOX, ('environment_id', 'intern_id', 'start_date', 'end_date'), ('notes',)),
    'sandbox.environment': (Module.SANDBOX, ('environment_type', 'status', 'is_archived'),
                            ('name', 'description', 'hostname', 'operating_system', 'access_requirements', 'access_instructions', 'administrative_notes')),
    'sandbox.exercise': (Module.SANDBOX, ('level', 'is_published', 'is_archived', 'resource_id'),
                         ('title', 'category', 'objective', 'prerequisites', 'instructions', 'expected_output')),
    'sandbox.serviceendpoint': (Module.SANDBOX, ('environment_id', 'status'), ('name', 'description', 'address', 'port')),
    'sandbox.learningmodule': (Module.SANDBOX, ('code', 'level', 'status'),
                               ('title', 'description', 'overview', 'notes', 'knowledge', 'tools', 'outcomes', 'outline',
                                'objectives', 'prerequisites', 'concepts', 'commands', 'checklist', 'resources')),
    'sandbox.traininglink': (Module.SANDBOX, ('name',), ('url', 'description', 'instructions')),
    'notifications.notification': (Module.NOTIFICATIONS, (), ('title', 'message')),
    'notifications.announcement': (Module.NOTIFICATIONS, ('status', 'pinned', 'expires_at', 'email'), ()),
}


def display_value(value):
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return str(value)


@receiver(pre_save)
def capture_previous(sender, instance, raw, update_fields, using, **kwargs):
    request = current_request.get()
    config = TRACKED_MODELS.get(sender._meta.label_lower)
    if raw or request is None or config is None or not instance.pk:
        return
    _, fields, hidden = config
    columns = (*fields, *hidden, 'password') if sender is User else (*fields, *hidden)
    if update_fields is not None and not set(columns).intersection(update_fields):
        return
    instance._audit_previous = sender._base_manager.using(using).filter(pk=instance.pk).values(*columns).first()


def classify(model, created, changes, previous, after):
    if created:
        return {
            'reporting.weeklyreport': Action.SUBMIT,
            'sandbox.assignment': Action.ASSIGN,
        }.get(model, Action.CREATE)
    if changes.get('is_archived'):
        return Action.ARCHIVE
    if 'is_published' in changes:
        return Action.PUBLISH if after['is_published'] else Action.UNPUBLISH
    if 'is_active' in changes:
        return Action.ACTIVATE if after['is_active'] else Action.DEACTIVATE
    if model in {'notifications.announcement', 'sandbox.learningmodule'} and 'status' in changes:
        return {
            'published': Action.PUBLISH,
            'draft': Action.UNPUBLISH,
            'archived': Action.ARCHIVE,
        }[after['status']]
    if model in {'reporting.observation', 'reporting.weeklyreport'}:
        if 'revision_number' in changes and model == 'reporting.weeklyreport':
            return Action.SUBMIT
        if 'status' in changes and after['status'] in {'approved', 'revision'}:
            return Action.REVIEW
    if model == 'sandbox.assignment' and 'end_date' in changes and not previous['end_date'] and after['end_date']:
        return Action.END_ASSIGNMENT
    return Action.UPDATE


@receiver(post_save)
def record_save(sender, instance, raw, created, update_fields, **kwargs):
    request = current_request.get()
    model = sender._meta.label_lower
    config = TRACKED_MODELS.get(model)
    previous = instance.__dict__.pop('_audit_previous', None)
    if raw or request is None or config is None or (not created and previous is None):
        return
    if model == 'notifications.notification' and (created or instance.kind != 'announcement'):
        return
    module, fields, hidden = config
    # Use the stored state for partial saves and model-computed fields.
    after = {field: getattr(instance, field) for field in (*fields, *hidden)}
    if update_fields is not None and previous is not None:
        after.update({field: value for field, value in previous.items() if field in after and field not in update_fields})
    if (
        sender is User and previous and previous['password'] != instance.password
        and request.resolver_match.url_name != 'login'
        and (update_fields is None or 'password' in update_fields)
    ):
        record_event(
            actor=request.user, module=Module.AUTH, action=Action.PASSWORD,
            description='Account password changed', target=instance,
        )
    changes = {field: after[field] for field in fields if created or previous[field] != after[field]}
    hidden_changes = [field for field in hidden if not created and previous[field] != after[field]]
    if not created and not changes and not hidden_changes:
        return
    action = classify(model, created, changes, previous, after)
    new = {field: display_value(value) for field, value in changes.items()}
    new.update(dict.fromkeys(hidden_changes, 'Changed (value withheld)'))
    record_event(
        actor=request.user, module=module, action=action,
        description=f'{action.label} {instance._meta.verbose_name}', target=instance,
        previous={field: display_value(previous[field]) for field in changes} if previous else {},
        new=new,
    )


@receiver(post_delete)
def record_deletion(sender, instance, **kwargs):
    request = current_request.get()
    config = TRACKED_MODELS.get(sender._meta.label_lower)
    if request is None or config is None:
        return
    module, fields, _ = config
    record_event(
        actor=request.user, module=module, action=Action.DELETE,
        description=f'Deleted {instance._meta.verbose_name}', target=instance,
        previous={field: display_value(getattr(instance, field)) for field in fields},
    )


@receiver(m2m_changed, sender=User.groups.through)
def record_role_change(sender, instance, action, reverse, pk_set, **kwargs):
    request = current_request.get()
    if request is None:
        return
    if reverse:
        if action in {'pre_add', 'pre_remove', 'pre_clear'}:
            users = instance.user_set.all() if pk_set is None else User.objects.filter(pk__in=pk_set)
            instance._audit_group_users = [
                (user, {group.name for group in user.groups.all()})
                for user in users.prefetch_related('groups')
            ]
        if action in {'post_add', 'post_remove', 'post_clear'}:
            for user, previous in instance.__dict__.pop('_audit_group_users', []):
                current = previous | {instance.name} if action == 'post_add' else previous - {instance.name}
                record_groups(request, user, previous, current)
        return
    if action in {'pre_add', 'pre_remove', 'pre_clear'}:
        instance._audit_previous_roles = set(instance.groups.values_list('name', flat=True))
    if action in {'post_add', 'post_remove', 'post_clear'}:
        current = set(instance.groups.values_list('name', flat=True))
        previous = instance.__dict__.pop('_audit_previous_roles', current)
        record_groups(request, instance, previous, current)


def record_groups(request, user, previous, current):
    if previous != current:
        record_event(
            actor=request.user, module=Module.USERS, action=Action.ROLES,
            description='Changed account roles', target=user,
            previous={'roles': ', '.join(sorted(previous))}, new={'roles': ', '.join(sorted(current))},
        )


@receiver(user_logged_in)
def record_login(sender, request, user, **kwargs):
    if request is not None:
        record_event(actor=user, module=Module.AUTH, action=Action.LOGIN, description='Successful sign-in', target=user)


@receiver(user_logged_out)
def record_logout(sender, request, user, **kwargs):
    if request is not None and user is not None:
        record_event(actor=user, module=Module.AUTH, action=Action.LOGOUT, description='Signed out', target=user)


@receiver(user_login_failed)
def record_login_failure(sender, credentials, request, **kwargs):
    if request is None:
        return
    # Accept only identifiers already present in the account table. Arbitrary
    # input could contain a password pasted into the username field.
    identifier = credentials.get(User.USERNAME_FIELD)
    user = User.objects.filter(**{User.USERNAME_FIELD: identifier}).first() if isinstance(identifier, str) and len(identifier) <= 150 else None
    record_event(
        actor=user, module=Module.AUTH, action=Action.LOGIN_FAILED,
        description='Failed sign-in attempt', target=user, outcome=AuditEvent.Outcome.FAILURE,
    )
