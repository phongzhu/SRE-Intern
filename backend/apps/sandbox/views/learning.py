from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.common.permissions import is_portal_admin, portal_admin_required

from ..forms.learning import LinkForm, ModuleForm
from ..models import LearningModule, TrainingLink
from ..permissions import is_intern
from ..selectors.learning import learning_data, progress_record, visible_modules
from ..services.learning import archive_module, move_module, save_module, save_progress


def current(user, **extra):
    return JsonResponse({**learning_data(user, is_portal_admin(user)), **extra})


def invalid(form):
    field, messages = next(iter(form.errors.items()))
    text = messages[0] if field == '__all__' else f'{field.capitalize()}: {messages[0]}'
    return JsonResponse({'error': text}, status=400)


@login_required
@require_safe
@never_cache
def data(request):
    if not is_portal_admin(request.user) and not is_intern(request.user):
        raise PermissionDenied
    return current(request.user)


@portal_admin_required
@require_POST
def module_save(request, pk=None):
    module = get_object_or_404(LearningModule, pk=pk) if pk else None
    form = ModuleForm(request.POST, instance=module)
    if not form.is_valid():
        return invalid(form)
    version = request.POST.get('version', '')
    try:
        module = save_module(form=form, version=int(version) if version.isascii() and version.isdecimal() else None)
    except ValidationError as problem:
        return JsonResponse({'error': problem.messages[0]}, status=409)
    return current(request.user, saved=module.pk)


@portal_admin_required
@require_POST
def module_action(request, pk):
    module = get_object_or_404(LearningModule, pk=pk)
    action = request.POST.get('action')
    if action in ('up', 'down'):
        move_module(module=module, step=-1 if action == 'up' else 1)
    elif action == 'archive':
        archive_module(module)
    else:
        return JsonResponse({'error': 'Choose a valid action.'}, status=400)
    return current(request.user)


@login_required
@require_POST
def progress(request, pk):
    if is_portal_admin(request.user) or not is_intern(request.user):
        raise PermissionDenied
    module = get_object_or_404(visible_modules(administrator=False), pk=pk)
    save_progress(intern=request.user, module=module, steps=request.POST.getlist('step'))
    return JsonResponse({'progress': progress_record(request.user)})


@portal_admin_required
@require_POST
def link_save(request, pk=None):
    link = get_object_or_404(TrainingLink, pk=pk) if pk else None
    form = LinkForm(request.POST, instance=link)
    if not form.is_valid():
        return invalid(form)
    form.save()
    return current(request.user)


@portal_admin_required
@require_POST
def link_delete(request, pk):
    get_object_or_404(TrainingLink, pk=pk).delete()
    return current(request.user)
