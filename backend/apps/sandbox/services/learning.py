from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import LearningModule, ModuleProgress


def _place(module, index):
    """Put a module at `index` within its level and renumber the level."""
    group = list(LearningModule.objects.select_for_update().filter(level=module.level).exclude(pk=module.pk))
    group.insert(max(0, min(index, len(group))), module)
    for position, item in enumerate(group):
        if item.position != position:
            item.position = position
            item.save(update_fields=('position',))


@transaction.atomic
def save_module(*, form, version=None):
    """Create or update a module. `form` must already be valid."""
    module = form.instance
    if module.pk:
        current = LearningModule.objects.select_for_update().get(pk=module.pk)
        if version != current.version:
            raise ValidationError('This module changed since you opened it. Reload the page and try again.')
        module.version = current.version + 1
        module.position = current.position
    module.updated_at = timezone.now()
    module.save()
    _place(module, form.cleaned_data['order'] - 1)
    return module


@transaction.atomic
def move_module(*, module, step):
    group = list(LearningModule.objects.select_for_update().filter(level=module.level).values_list('pk', flat=True))
    index = group.index(module.pk) + step
    if 0 <= index < len(group):
        _place(module, index)


@transaction.atomic
def archive_module(module):
    module = LearningModule.objects.select_for_update().get(pk=module.pk)
    module.status = LearningModule.Status.ARCHIVED
    module.version += 1
    module.updated_at = timezone.now()
    module.save(update_fields=('status', 'version', 'updated_at'))


def save_progress(*, intern, module, steps):
    """Keep only steps that are in the current outline."""
    chosen = set(steps)
    ModuleProgress.objects.update_or_create(intern=intern, module=module, defaults={
        'steps': [step for step in module.outline if step in chosen], 'updated_at': timezone.now(),
    })
