from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import SuspiciousFileOperation
from django.core.paginator import Paginator
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from apps.common.permissions import is_portal_admin, portal_admin_required

from ..forms import ResourceForm
from ..models import Resource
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
    return render(request, template, {
        'resources': page,
        'query': query,
        'kind_filter': kind,
        'status_filter': status,
        'resource_kinds': Resource.Kind.choices,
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
            form = ResourceForm(request.POST, request.FILES, instance=resource)
            if form.is_valid():
                resource = save_resource(form, previous_document=previous_document)
                messages.success(request, f'{resource.title} was saved.')
                return redirect('resources:home')
    else:
        resource = get_object_or_404(Resource, pk=pk) if pk is not None else Resource()
        form = ResourceForm(instance=resource)

    return render(request, 'resources/form.html', {
        'form': form,
        'resource': resource,
        'page_title': 'Edit resource' if pk is not None else 'Add resource',
    })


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
