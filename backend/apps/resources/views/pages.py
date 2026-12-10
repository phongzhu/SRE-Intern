from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import SuspiciousFileOperation
from django.core.paginator import Paginator
from django.db import transaction
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe

from apps.common.permissions import is_portal_admin, portal_admin_required
from apps.notifications.services.notifications import active_interns, notify

from ..forms import ResourceForm
from ..models import Resource, ResourceType
from ..selectors import filter_resources, visible_resources
from ..services import save_resource


@login_required
def home(request):
    administrator = is_portal_admin(request.user)
    query = request.GET.get('q', '').strip()
    kind = request.GET.get('kind', '')
    status = request.GET.get('status', '') if administrator else ''
    resources = filter_resources(
        visible_resources(administrator=administrator),
        query=query,
        kind=kind,
        status=status,
    )
    page = Paginator(resources, 20).get_page(request.GET.get('page'))
    template = 'resources/management.html' if administrator else 'resources/home.html'
    resource_types = ResourceType.objects.values_list('name', flat=True)
    return render(request, template, {
        'resources': page,
        'query': query,
        'kind_filter': kind,
        'status_filter': status,
        'resource_kinds': sorted(resource_types, key=str.casefold),
    })


@login_required
def detail(request, pk):
    resource = get_object_or_404(visible_resources(administrator=is_portal_admin(request.user)), pk=pk)
    return render(request, 'resources/detail.html', {'resource': resource})


@portal_admin_required
@require_http_methods(['GET', 'POST'])
def edit(request, pk=None):
    if request.method == 'POST':
        with transaction.atomic():
            resource = get_object_or_404(Resource.objects.select_for_update(), pk=pk) if pk is not None else Resource()
            previous_document = resource.document.name
            was_published = resource.pk is not None and resource.is_published
            form = ResourceForm(request.POST, request.FILES, instance=resource)
            if form.is_valid():
                resource = save_resource(form, previous_document=previous_document)
                if resource.is_published and not was_published:
                    notify(
                        users=active_interns(), title='New resource published', message=resource.title,
                        source='Resources', target_url=reverse('resources:detail', args=(resource.pk,)),
                    )
                messages.success(request, f'{resource.title} was saved.')
                return redirect('resources:home')
    else:
        resource = get_object_or_404(Resource, pk=pk) if pk is not None else Resource()
        form = ResourceForm(instance=resource)

    return render(request, 'resources/form.html', {
        'form': form,
        'resource': resource,
        'page_title': 'Edit resource' if pk is not None else 'Add resource',
        'resource_types': ResourceType.objects.all(),
        'existing_resources': Resource.objects.order_by('title', 'pk'),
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
    resource = get_object_or_404(
        visible_resources(administrator=is_portal_admin(request.user)),
        pk=pk,
        kind=Resource.Kind.DOCUMENT,
    )
    try:
        document = resource.document.open('rb')
    except (FileNotFoundError, SuspiciousFileOperation) as error:
        raise Http404('This document is unavailable.') from error
    response = FileResponse(
        document,
        content_type='application/octet-stream',
        as_attachment=True,
        filename=resource.document_name,
    )
    response['Cache-Control'] = 'private, no-store'
    return response
