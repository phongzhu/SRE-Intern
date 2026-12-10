import csv
from itertools import chain

from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_safe

from apps.common.permissions import portal_admin_required
from apps.reporting.services.exports import render_pdf
from ..forms import AuditFilters
from ..models import AuditEvent
from ..selectors import change_rows, filter_events, summary
from ..services import record_event
from ..services.documents import HEADERS, event_row, render_xlsx


@portal_admin_required
@require_safe
def home(request):
    form = AuditFilters(request.GET)
    valid = form.is_valid()
    events = filter_events(form.cleaned_data) if valid else AuditEvent.objects.none()
    page = Paginator(events, 25).get_page(request.GET.get('page'))
    for event in page:
        event.changes = list(change_rows(event))
    query = request.GET.copy()
    query.pop('page', None)
    query.pop('format', None)
    return render(request, 'audit/home.html', {
        'form': form, 'page': page, 'summary': summary(), 'query': query.urlencode(),
        'export_available': valid and request.method == 'GET',
    })


@portal_admin_required
@require_safe
def detail(request, pk):
    event = get_object_or_404(AuditEvent, pk=pk)
    event.changes = list(change_rows(event))
    return render(request, 'audit/detail.html', {'event': event})


def safe_cell(value):
    text = '' if value is None else str(value)
    if text.lstrip().startswith(('=', '+', '-', '@')) or text.startswith(('\t', '\r', '\n')):
        return "'" + text
    return text


@portal_admin_required
@require_safe
def export(request):
    form = AuditFilters(request.GET)
    if not form.is_valid():
        return HttpResponse('Invalid audit filters.', status=400)
    file_format = request.GET.get('format', 'csv')
    content_types = {
        'csv': 'text/csv; charset=utf-8',
        'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'pdf': 'application/pdf',
    }
    if file_format not in content_types:
        return HttpResponse('Invalid export format.', status=400)
    response = HttpResponse(content_type=content_types[file_format])
    response['Content-Disposition'] = f'attachment; filename="audit-trail.{file_format}"'
    response['Cache-Control'] = 'private, no-store'
    if request.method == 'HEAD':
        return response

    rows = [event_row(event) for event in filter_events(form.cleaned_data).iterator(chunk_size=1000)]
    if file_format == 'xlsx':
        response.content = render_xlsx(chain((HEADERS,), rows))
    elif file_format == 'pdf':
        html = render_to_string('audit/export_pdf.html', {'headings': HEADERS, 'rows': rows})
        response.content = render_pdf(html=html)
    else:
        csv.writer(response).writerows(map(safe_cell, row) for row in chain((HEADERS,), rows))

    record_event(
        actor=request.user, module=AuditEvent.Module.AUDIT, action=AuditEvent.Action.EXPORT,
        description='Exported audit logs', new={'record_count': len(rows), 'format': file_format.upper()},
    )
    return response
