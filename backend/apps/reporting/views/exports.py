from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.common.permissions import is_portal_admin
from ..forms import ExportForm
from ..models import WeeklyReport
from ..permissions import require_report_access
from ..selectors import export_dataset, observation_utilization_chart
from ..services.daily import weekly_accomplishments
from ..services.exports import render_pdf
from ..services.documents import render_docx


@login_required
def export_pdf(request):
    if not is_portal_admin(request.user):
        raise PermissionDenied
    form = ExportForm(request.GET or None)
    if not request.GET:
        return redirect(f"{reverse('reporting:home')}?tab=exports")
    if not form.is_valid():
        return render(request, 'reporting/admin/export.html', {'export_form': form}, status=400)
    cleaned = form.cleaned_data
    rows = export_dataset(
        report_type=cleaned['report_type'],
        intern=cleaned.get('intern'),
        start_date=cleaned.get('start_date'),
        end_date=cleaned.get('end_date'),
    )
    report_type = cleaned['report_type']
    summary = {}
    charts = []
    if report_type == 'observations':
        summary = {condition: rows.filter(condition=condition).count() for condition in ('normal', 'caution', 'critical')}
    elif report_type == 'weekly':
        summary = {status: rows.filter(status=status).count() for status in ('pending', 'revision', 'approved')}
    else:
        summary = {'submitted': rows.filter(has_report=True).count(), 'not_submitted': rows.filter(has_report=False).count()}
    if cleaned.get('include_charts') and report_type == 'observations':
        charts = observation_utilization_chart(rows)
    context = {
        'report_type': report_type,
        'rows': rows,
        'summary': summary,
        'include_summary': cleaned.get('include_summary'),
        'include_details': cleaned.get('include_details'),
        'include_charts': cleaned.get('include_charts'),
        'include_feedback': cleaned.get('include_feedback'),
        'charts': charts,
        'chart_total': sum(summary.values()),
        'start_date': cleaned.get('start_date'),
        'end_date': cleaned.get('end_date'),
        'generated_at': timezone.now(),
    }
    if cleaned['file_format'] == 'docx':
        document = render_docx(context)
        response = HttpResponse(document, content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
        response['Content-Disposition'] = f'attachment; filename="etap-{report_type}-report.docx"'
        record_event(actor=request.user, module=AuditEvent.Module.REPORTS, action=AuditEvent.Action.EXPORT,
                     description='Exported consolidated report', new={'format': 'DOCX', 'type': report_type})
        return response
    html = render_to_string('reporting/pdf/consolidated.html', context)
    pdf = render_pdf(html=html, base_url=request.build_absolute_uri('/'))
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="etap-{report_type}-report.pdf"'
    record_event(actor=request.user, module=AuditEvent.Module.REPORTS, action=AuditEvent.Action.EXPORT,
                 description='Exported consolidated report', new={'format': 'PDF', 'type': report_type})
    return response


@login_required
def weekly_report_pdf(request, pk):
    report = get_object_or_404(WeeklyReport.objects.select_related('intern', 'reviewed_by'), pk=pk)
    require_report_access(request.user, report.intern_id)
    html = render_to_string('reporting/pdf/weekly_report.html', {
        'report': report,
        'daily_accomplishments': weekly_accomplishments(report.intern, report.week_start, report.week_end),
        'observations': report.intern.observations.filter(observed_at__date__gte=report.week_start, observed_at__date__lte=report.week_end),
    })
    pdf = render_pdf(html=html, base_url=request.build_absolute_uri('/'))
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="weekly-report-{report.pk}.pdf"'
    record_event(actor=request.user, module=AuditEvent.Module.REPORTS, action=AuditEvent.Action.EXPORT,
                 description='Exported weekly report PDF', target=report)
    return response
