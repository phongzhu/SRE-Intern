from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, SuspiciousFileOperation
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.notifications.services.notifications import notify
from apps.common.permissions import is_portal_admin, portal_admin_required
from apps.accounts.permissions import can_manage_account
from apps.accounts.roles import INTERN
from apps.accounts.selectors.workspace import get_workspace_branding
from ..forms import ManagedUserCreateForm, ManagedUserForm, ProfileSettingsForm
from ..models import User

@portal_admin_required
def home(request):
    users = User.objects.select_related('mentor').prefetch_related('groups').order_by('last_name', 'first_name', 'username')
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
    })


@portal_admin_required
def create_user(request):
    if request.method == 'POST':
        form = ManagedUserCreateForm(request.POST, can_manage_roles=request.user.is_superuser)
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
                if user.groups.filter(name=INTERN).exists():
                    notify(
                        users=[user], title='Portal account created',
                        message='Your internship portal account is ready.',
                        source='Accounts', target_url=reverse('dashboard'),
                    )
            messages.success(request, f'Account for {user.get_full_name() or user.username} was created.')
            return redirect('accounts:home')
    else:
        form = ManagedUserCreateForm(
            initial={'groups': Group.objects.filter(name=INTERN).first()},
            can_manage_roles=request.user.is_superuser,
        )
    return render(request, 'accounts/user_form.html', {'form': form, 'page_title': 'Add an account'})


@portal_admin_required
def edit_user(request, user_id):
    managed_user = get_object_or_404(User, pk=user_id)
    if not can_manage_account(request.user, managed_user):
        raise PermissionDenied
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
    valid_tabs = {'profile', 'workspace', 'appearance', 'character', 'security'}
    branding_owner = get_workspace_branding()
    can_manage_branding = (
        is_portal_admin(request.user)
        and branding_owner is not None
        and branding_owner.pk == request.user.pk
    )
    active_tab = request.POST.get('active_tab', 'profile') if request.method == 'POST' else request.GET.get('tab', 'profile')
    if active_tab not in valid_tabs or (active_tab == 'workspace' and not can_manage_branding):
        active_tab = 'profile'
    old_avatar_name = request.user.avatar.name
    old_company_logo_name = request.user.company_logo.name
    if request.method == 'POST':
        form = ProfileSettingsForm(request.POST, request.FILES, instance=request.user, can_manage_branding=can_manage_branding)
        if form.is_valid():
            user = form.save(commit=False)
            if form.cleaned_data.get('remove_avatar') and not request.FILES.get('avatar'):
                user.avatar = ''
            if form.cleaned_data.get('remove_company_logo') and not request.FILES.get('company_logo'):
                user.company_logo = ''
            user.save()
            for old_name, new_name in ((old_avatar_name, user.avatar.name), (old_company_logo_name, user.company_logo.name)):
                if old_name and old_name != new_name:
                    try:
                        default_storage.delete(old_name)
                    except (OSError, SuspiciousFileOperation):
                        pass
            messages.success(request, 'Your profile and appearance settings have been saved.')
            return redirect(f"{reverse('accounts:ui_settings')}?tab={active_tab}")
    else:
        form = ProfileSettingsForm(instance=request.user, can_manage_branding=can_manage_branding)
    return render(request, 'accounts/ui_settings.html', {
        'form': form,
        'active_tab': active_tab,
        'can_manage_branding': can_manage_branding,
    })


def _private_image_response(image, description):
    if not image:
        raise Http404(f'No {description} is set.')
    content_type = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.webp': 'image/webp',
    }.get(Path(image.name).suffix.lower())
    if not content_type:
        raise Http404(f'Unsupported {description}.')
    try:
        response = FileResponse(image.open('rb'), content_type=content_type)
    except (FileNotFoundError, OSError, SuspiciousFileOperation) as error:
        raise Http404(f'{description.capitalize()} is unavailable.') from error
    response['Cache-Control'] = 'private, no-store'
    return response


@login_required
def avatar(request):
    return _private_image_response(request.user.avatar, 'profile picture')


@login_required
def company_logo(request):
    return _private_image_response(request.user.company_logo, 'company logo')


def workspace_logo(request):
    branding = get_workspace_branding()
    if not branding or not branding.company_logo:
        raise Http404('No workspace logo is set.')
    return _private_image_response(branding.company_logo, 'workspace logo')
