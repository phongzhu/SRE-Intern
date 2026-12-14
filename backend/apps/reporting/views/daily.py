from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe

from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.scheduling.selectors import UNCONFIGURED, schedule_rows
from apps.tasks.selectors import task_access

from ..models import DailyReport
from ..services.daily import snapshot
from ..services.exports import render_pdf


class DailyForm(forms.Form):
    notes = forms.CharField(required=False, max_length=4000, widget=forms.Textarea(attrs={'rows': 4}))
    issues = forms.CharField(required=False, max_length=4000, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        if kind == DailyReport.Kind.SOD:
            self.fields['notes'].label = 'Other planned activities'
            self.fields.pop('issues')
        else:
            self.fields['notes'].label = 'Remarks and additional activities'


def visible_reports(user):
    role = task_access(user)
    reports = DailyReport.objects.select_related('intern')
    if role == 'mentor':
        return reports.filter(intern__mentor=user)
    if role == 'intern':
        return reports.filter(intern=user)
    return reports



@login_required
@require_http_methods(['GET', 'POST'])
def home(request):
    role = task_access(request.user)
    reports = visible_reports(request.user)
    day = timezone.localdate()
    kind = request.GET.get('kind', DailyReport.Kind.SOD)
    if kind not in DailyReport.Kind.values:
        kind = DailyReport.Kind.SOD
    existing = None
    form = None
    rows = []
    availability = None
    day_off = False
    if role == 'intern':
        existing = reports.filter(date=day, kind=kind).first()
        if not existing:
            rows = snapshot(request.user, day, kind)
            cell = schedule_rows([request.user], [day])[0][1][0]
            availability = cell.label
            day_off = not cell.is_working and cell.availability != UNCONFIGURED
            if not day_off:
                form = DailyForm(request.POST if request.method == 'POST' else None, kind=kind)
    if request.method == 'POST':
        if role != 'intern':
            raise PermissionDenied
        if existing:
            return redirect('reporting:daily_detail', pk=existing.pk)
        if form and form.is_valid():
            with transaction.atomic():
                report, created = DailyReport.objects.get_or_create(
                    intern=request.user, date=day, kind=kind,
                    defaults={'availability': availability, 'task_snapshot': rows, 'notes': form.cleaned_data['notes'],
                              'issues': form.cleaned_data.get('issues', '')},
                )
                if created:
                    record_event(actor=request.user, module=AuditEvent.Module.REPORTS, action=AuditEvent.Action.SUBMIT,
                                 description=f'Submitted {report.get_kind_display().lower()} report', target=report)
            return redirect('reporting:daily_detail', pk=report.pk)
    return render(request, 'reporting/daily.html', {
        'reports': reports[:100], 'role': role, 'kind': kind, 'form': form, 'day': day,
        'rows': rows, 'availability': availability, 'existing': existing, 'day_off': day_off,
    })


@login_required
@require_safe
def detail(request, pk):
    report = get_object_or_404(visible_reports(request.user), pk=pk)
    return render(request, 'reporting/daily_detail.html', {'report': report})


@login_required
@require_safe
def pdf(request, pk):
    report = get_object_or_404(visible_reports(request.user), pk=pk)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{report.kind}-{report.date}.pdf"'
    if request.method == 'GET':
        response.content = render_pdf(html=render_to_string('reporting/pdf/daily.html', {'report': report}))
        record_event(actor=request.user, module=AuditEvent.Module.REPORTS, action=AuditEvent.Action.EXPORT,
                     description='Exported daily report PDF', target=report)
    return response
