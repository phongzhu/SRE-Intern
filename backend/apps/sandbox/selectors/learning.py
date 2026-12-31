from django.contrib.auth import get_user_model

from apps.notifications.services.notifications import active_interns

from ..forms.learning import LISTS
from ..models import LearningModule, ModuleProgress, TrainingLink

TEXT = ('code', 'title', 'description', 'overview', 'notes', 'knowledge', 'tools', 'outcomes')


def visible_modules(administrator):
    """Drafts and archived modules are for admins only."""
    modules = LearningModule.objects.all()
    return modules if administrator else modules.filter(status=LearningModule.Status.PUBLISHED)


def _module(module):
    return {
        'id': module.pk, 'level': module.get_level_display(), 'status': module.get_status_display(),
        'version': module.version, 'updated': module.updated_at.isoformat(),
        **{name: getattr(module, name) for name in (*TEXT, *LISTS)},
    }


def _record(person, rows):
    return {
        'name': person.get_full_name() or person.username,
        'checks': {row.module_id: row.steps for row in rows},
        'updated': max((row.updated_at for row in rows), default=None),
    }


def progress_record(user):
    return _record(user, list(ModuleProgress.objects.filter(intern=user)))


def intern_records():
    people = active_interns().prefetch_related('module_progress').order_by('first_name', 'last_name', 'username')
    return [_record(person, list(person.module_progress.all())) for person in people]


def learning_data(user, administrator):
    data = {
        'modules': [_module(module) for module in visible_modules(administrator)],
        'links': list(TrainingLink.objects.values('id', 'name', 'url', 'description', 'instructions', 'is_sandbox')),
    }
    if administrator:
        data['interns'] = intern_records()
    else:
        data['progress'] = progress_record(user)
    return data
