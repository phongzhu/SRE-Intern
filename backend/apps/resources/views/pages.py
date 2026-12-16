from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import PermissionDenied, SuspiciousFileOperation
from django.core.paginator import Paginator
from django.db import transaction
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe
from django.views.decorators.clickjacking import xframe_options_sameorigin

from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.common.permissions import is_portal_admin, portal_admin_required
from apps.notifications.services.notifications import active_interns, notify

from ..forms import ResourceForm
from ..models import Resource, ResourceType
from ..selectors import can_add_resources, filter_resources, visible_resources
from ..services import lock_resource_types, remove_resources, save_resource
from ..services.previews import OFFICE_TYPES, extract_office_preview, extract_word_preview


PREVIEW_TYPES = {
    '.pdf': 'application/pdf',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.txt': 'text/plain; charset=utf-8',
    '.md': 'text/plain; charset=utf-8',
    '.csv': 'text/plain; charset=utf-8',
}


@login_required
def home(request):
    administrator = is_portal_admin(request.user)
    query = request.GET.get('q', '').strip()
    kind = request.GET.get('kind', '')
    can_add = can_add_resources(request.user)
    status = request.GET.get('status', '') if can_add else ''
    resources = filter_resources(
        visible_resources(request.user),
        query=query,
        kind=kind,
        status=status,
    )
    page = Paginator(resources, 20).get_page(request.GET.get('page'))
    template = 'resources/management.html' if administrator else 'resources/home.html'
    resource_types = ResourceType.objects.values_list('name', flat=True)
    return render(request, template, {
        'resources': page,
        'can_add_resources': can_add,
        'query': query,
        'kind_filter': kind,
        'status_filter': status,
        'resource_kinds': sorted(resource_types, key=str.casefold),
    })


@login_required
def detail(request, pk):
    resource = get_object_or_404(visible_resources(request.user), pk=pk)
    return render(request, 'resources/detail.html', {
        'resource': resource, **file_preview_context(resource),
        'can_edit_resource': is_portal_admin(request.user) or resource.mentor_id == request.user.pk,
    })


def file_preview_context(resource):
    extension = Path(resource.document_name).suffix.lower()
    return {
        'previewable': extension in PREVIEW_TYPES,
        'word_preview': extract_word_preview(resource.document) if extension == '.docx' else [],
        'office_preview': extract_office_preview(resource.document, extension) if extension in OFFICE_TYPES else [],
    }


@login_required
@require_http_methods(['GET', 'POST'])
def edit(request, pk=None):
    if not can_add_resources(request.user):
        raise PermissionDenied
    administrator = is_portal_admin(request.user)
    editable = Resource.objects.all() if administrator else Resource.objects.filter(mentor=request.user)
    new_resource = Resource(mentor=None if administrator else request.user)
    if request.method == 'POST':
        with transaction.atomic():
            lock_resource_types()
            resource = get_object_or_404(editable.select_for_update(), pk=pk) if pk is not None else new_resource
            previous_document = resource.document.name
            was_published = resource.pk is not None and resource.is_published
            form = ResourceForm(request.POST, request.FILES, instance=resource)
            if form.is_valid():
                resource = save_resource(form, previous_document=previous_document)
                if resource.is_published and not was_published:
                    recipients = active_interns()
                    if resource.mentor_id:
                        recipients = recipients.filter(mentor_id=resource.mentor_id)
                        if resource.audience == Resource.Audience.SELECTED:
                            recipients = recipients.filter(pk__in=resource.selected_interns.values('pk'))
                    notify(
                        users=recipients, title='New resource published', message=resource.title,
                        source='Resources', target_url=reverse('resources:detail', args=(resource.pk,)),
                    )
                messages.success(request, f'{resource.title} was saved.')
                return redirect('resources:home')
    else:
        resource = get_object_or_404(editable, pk=pk) if pk is not None else new_resource
        form = ResourceForm(instance=resource)

    stored = editable.get(pk=pk) if pk is not None and request.method == 'POST' else resource
    current_file = stored if stored.pk and stored.document else None
    return render(request, 'resources/form.html', {
        'current_file': current_file,
        **(file_preview_context(current_file) if current_file else {}),
        'form': form,
        'resource': resource,
        'page_title': 'Edit resource' if pk is not None else 'Add resource',
        'resource_types': ResourceType.objects.all(),
        'existing_resources': editable.order_by('title', 'pk'),
    })


@portal_admin_required
@require_http_methods(['POST'])
def create_type(request):
    name = ' '.join(request.POST.get('name', '').split())
    content_kind = request.POST.get('content_kind', '')
    valid_kinds = {value for value, _ in ResourceType.ContentKind.choices}
    if not name:
        return JsonResponse({'error': 'Enter a type name.'}, status=400)
    if len(name) > 60:
        return JsonResponse({'error': 'Type names must be 60 characters or fewer.'}, status=400)
    if content_kind not in valid_kinds:
        return JsonResponse({'error': 'Choose how this type will provide its content.'}, status=400)

    resource_type = ResourceType.objects.filter(name__iexact=name).first()
    created = resource_type is None
    if created:
        resource_type = ResourceType.objects.create(name=name, content_kind=content_kind)
    return JsonResponse({
        'name': resource_type.name,
        'content_kind': resource_type.content_kind,
        'created': created,
    }, status=201 if created else 200)


@login_required
@require_safe
def download(request, pk):
    return document_response(request, pk, inline=False)


@login_required
@require_safe
@xframe_options_sameorigin
def preview(request, pk):
    return document_response(request, pk, inline=True)


def document_response(request, pk, *, inline):
    resource = get_object_or_404(
        visible_resources(request.user),
        pk=pk,
        kind=Resource.Kind.DOCUMENT,
    )
    content_type = PREVIEW_TYPES.get(Path(resource.document_name).suffix.lower()) if inline else 'application/octet-stream'
    if not content_type:
        raise Http404('A preview is unavailable for this file type.')
    try:
        document = resource.document.open('rb')
    except (FileNotFoundError, SuspiciousFileOperation) as error:
        raise Http404('This document is unavailable.') from error
    response = FileResponse(
        document,
        content_type=content_type,
        as_attachment=not inline,
        filename=resource.document_name,
    )
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@portal_admin_required
@require_safe
def manage_types(request):
    return render(request, 'resources/types.html', {'resource_types': ResourceType.objects.all()})


def removal_context(resource_type, resources, types):
    kinds = {resource.kind for resource in resources} or {resource_type.content_kind}
    replacements = sorted(
        (item for item in types if item.pk != resource_type.pk and kinds == {item.content_kind}),
        key=lambda item: item.name.casefold(),
    )
    inventory = [resource_type.pk, [[item.pk, item.updated_at.isoformat()] for item in resources]]
    return {
        'resource_type': resource_type,
        'linked_resources': resources,
        'replacements': replacements,
        'confirmation': signing.dumps(inventory, salt='resources.remove-type'),
    }, inventory


@portal_admin_required
@require_http_methods(['GET', 'POST'])
@transaction.atomic
def remove_type(request, pk):
    types = lock_resource_types() if request.method == 'POST' else ResourceType.objects.in_bulk()
    resource_type = types.get(pk)
    if resource_type is None:
        raise Http404
    linked = Resource.objects.filter(resource_type__iexact=resource_type.name).order_by('pk')
    resources = list(linked.select_for_update() if request.method == 'POST' else linked)
    context, inventory = removal_context(resource_type, resources, types.values())
    if request.method == 'GET':
        return render(request, 'resources/remove_type.html', context)

    try:
        reviewed = signing.loads(request.POST.get('confirmation', ''), salt='resources.remove-type', max_age=3600)
    except signing.BadSignature:
        reviewed = None
    if reviewed != inventory:
        context['error'] = 'The linked resources changed or this confirmation expired. Review the list and confirm again.'
        return render(request, 'resources/remove_type.html', context, status=409)

    action = request.POST.get('action')
    replacement = None
    if resources and action == 'move':
        replacement = next((item for item in context['replacements'] if str(item.pk) == request.POST.get('replacement')), None)
        if replacement is None:
            context['error'] = 'Choose a compatible destination type.'
            return render(request, 'resources/remove_type.html', context, status=400)
        for resource in resources:
            resource.resource_type = replacement.name
            resource.save(update_fields=('resource_type', 'updated_at'))
    elif (resources and action != 'delete_resources') or (not resources and action != 'remove_empty'):
        context['error'] = 'Choose how to handle the linked resources before removing the type.'
        return render(request, 'resources/remove_type.html', context, status=400)
    elif resources:
        remove_resources(resources)

    name = resource_type.name
    record_event(
        actor=request.user, module=AuditEvent.Module.RESOURCES, action=AuditEvent.Action.DELETE,
        description='Removed resource type', target=resource_type,
        previous={'name': name, 'linked_resource_count': len(resources)},
        new={'destination': replacement.name if replacement else None},
    )
    resource_type.delete()
    if replacement:
        messages.success(request, f'Type {name} removed. Its resources were moved to {replacement.name}.')
    elif resources:
        messages.success(request, f'Type {name} and its linked resources were removed.')
    else:
        messages.success(request, f'Type {name} removed.')
    return redirect('resources:manage_types')
