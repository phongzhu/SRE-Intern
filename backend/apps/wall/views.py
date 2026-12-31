from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from .forms import CommentForm, PostForm, ReportForm
from .permissions import wall_role
from .selectors import visible_posts, wall_data
from .services import add_comment, moderate_post, report_post, save_post


def current(request):
    return JsonResponse(wall_data(request.user, wall_role(request.user)))


def invalid(form):
    field, messages = next(iter(form.errors.items()))
    return JsonResponse({'error': f'{field.capitalize()}: {messages[0]}'}, status=400)


@login_required
@require_safe
@never_cache
def data(request):
    return current(request)


@login_required
@require_POST
def save(request, pk=None):
    post = get_object_or_404(visible_posts(), pk=pk, author=request.user) if pk else None
    form = PostForm(request.POST)
    if not form.is_valid():
        return invalid(form)
    save_post(user=request.user, role=wall_role(request.user), values=form.cleaned_data, post=post)
    return current(request)


@login_required
@require_POST
def delete(request, pk):
    get_object_or_404(visible_posts(), pk=pk, author=request.user).delete()
    return current(request)


@login_required
@require_POST
def comment(request, pk):
    post = get_object_or_404(visible_posts(), pk=pk)
    form = CommentForm(request.POST, post=post)
    if not form.is_valid():
        return invalid(form)
    add_comment(user=request.user, role=wall_role(request.user), post=post, **form.cleaned_data)
    return current(request)


@login_required
@require_POST
def report(request, pk):
    post = get_object_or_404(visible_posts(), pk=pk)
    form = ReportForm(request.POST)
    if not form.is_valid():
        return invalid(form)
    report_post(user=request.user, post=post, reason=form.cleaned_data['reason'])
    return current(request)


@login_required
@require_POST
def moderate(request, pk):
    role = wall_role(request.user)
    post = get_object_or_404(visible_posts(), pk=pk)
    try:
        moderate_post(user=request.user, role=role, post=post, action=request.POST.get('action'))
    except ValidationError as problem:
        return JsonResponse({'error': problem.messages[0]}, status=409)
    return current(request)
