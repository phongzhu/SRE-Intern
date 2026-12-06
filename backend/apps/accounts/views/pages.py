from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.common.permissions import portal_admin_required
from ..forms import ManagedUserCreateForm, ManagedUserForm, ProfileSettingsForm
from ..models import User

@portal_admin_required
def home(request):
    users = User.objects.prefetch_related('groups').order_by('last_name', 'first_name', 'username')
    query = request.GET.get('q', '').strip()
    if query:
        users = users.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )
    paginator = Paginator(users, 25)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'accounts/home.html', {
        'users': page,
        'query': query,
        'total_users': paginator.count,
        'active_users': User.objects.filter(is_active=True).count(),
        'role_groups': Group.objects.filter(name__in=('Admin', 'Intern')).order_by('name'),
    })


@portal_admin_required
def create_user(request):
    if request.method == 'POST':
        form = ManagedUserCreateForm(request.POST, can_manage_roles=request.user.is_superuser)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Account for {user.get_full_name() or user.username} was created.')
            return redirect('accounts:home')
    else:
        form = ManagedUserCreateForm(
            initial={'groups': Group.objects.filter(name='Intern')},
            can_manage_roles=request.user.is_superuser,
        )
    return render(request, 'accounts/user_form.html', {'form': form, 'page_title': 'Add an account'})


@portal_admin_required
def edit_user(request, user_id):
    managed_user = get_object_or_404(User, pk=user_id)
    if request.method == 'POST':
        form = ManagedUserForm(request.POST, instance=managed_user, can_manage_roles=request.user.is_superuser)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Account for {user.get_full_name() or user.username} was updated.')
            return redirect('accounts:home')
    else:
        form = ManagedUserForm(instance=managed_user, can_manage_roles=request.user.is_superuser)
    return render(request, 'accounts/user_form.html', {
        'form': form,
        'page_title': f'Edit {managed_user.get_full_name() or managed_user.username}',
        'managed_user': managed_user,
    })


@login_required
def ui_settings(request):
    old_avatar_name = request.user.avatar.name
    if request.method == 'POST':
        form = ProfileSettingsForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            user = form.save(commit=False)
            if form.cleaned_data.get('remove_avatar') and not request.FILES.get('avatar'):
                user.avatar = ''
            user.save()
            if old_avatar_name and old_avatar_name != user.avatar.name:
                try:
                    default_storage.delete(old_avatar_name)
                except (OSError, SuspiciousFileOperation):
                    pass
            messages.success(request, 'Your profile and appearance settings have been saved.')
            return redirect('accounts:ui_settings')
    else:
        form = ProfileSettingsForm(instance=request.user)
    return render(request, 'accounts/ui_settings.html', {'form': form})


@login_required
def avatar(request):
    image = request.user.avatar
    if not image:
        raise Http404('No profile picture is set.')
    content_type = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.webp': 'image/webp',
    }.get(Path(image.name).suffix.lower())
    if not content_type:
        raise Http404('Unsupported profile picture.')
    try:
        response = FileResponse(image.open('rb'), content_type=content_type)
    except (FileNotFoundError, OSError, SuspiciousFileOperation) as error:
        raise Http404('Profile picture is unavailable.') from error
    response['Cache-Control'] = 'private, no-store'
    return response
