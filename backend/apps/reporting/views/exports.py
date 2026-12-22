from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_GET

from apps.audit.models import AuditEvent
from apps.audit.services import record_event

from ..models import Report
from ..permissions import report_role
from ..selectors.reports import display_name, visible_reports
from ..services.exports import render_pdf, render_xlsx
from .reports import number, parse_day

# Key: title, report kind (None for all) and layout.
FORMATS = {
    'daily': ('Daily Reports', 'daily', 'full'),
    'consolidated': ('Consolidated Daily Reports', 'daily', 'grouped'),
    'weekly': ('Weekly Activity Reports', 'weekly', 'full'),
    'technical': ('Technical Reports', 'technical', 'full'),
    'accomplishments': ('Internship Accomplishment Summary', None, 'grouped'),
    'submissions': ('Report Submission Summary', None, 'counts'),
}
LABELS = {
    'shift': 'Assigned shift', 'hours': 'Reported hours', 'category': 'Category', 'task': 'Related task',
    'experience': 'Experience', 'activities': 'Activities', 'pending': 'Pending tasks', 'description': 'Short description',
    'objective': 'Objective', 'method': 'Procedure or methodology', 'problems': 'Problems encountered',
    'results': 'Results and findings', 'conclusion': 'Conclusion and recommendations', 'artifacts': 'Artifacts',
}
MAX_REPORTS = 200


def label(kind, key):
    if kind == Report.Kind.WEEKLY and key == 'activities':
        return 'Tasks finished'
    if kind == Report.Kind.WEEKLY and key == 'problems':
        return 'Challenges encountered'
    return LABELS[key]


def summary(report):
    content = report.content
    return next((content[key] for key in ('activities', 'experience', 'results', 'description') if content.get(key)), '')


def people(reports):
    groups = {}
    for report in reports:
        groups.setdefault(report.owner_id, []).append(report)
    return [
        {
            'name': display_name(rows[0].owner), 'reports': [{'report': row, 'summary': summary(row)} for row in rows],
            'hours': sum(float(row.content.get('hours') or 0) for row in rows),
            'counts': [(text, sum(row.status == value for row in rows)) for value, text in Report.Status.choices],
        }
        for rows in groups.values()
    ]


@login_required
@require_GET
def export(request):
    reports = visible_reports(request.user, report_role(request.user)).prefetch_related('files')
    title, kind, layout = FORMATS.get(request.GET.get('report'), FORMATS['daily'])
    if kind:
        reports = reports.filter(kind=kind)
    if request.GET.get('owner'):
        reports = reports.filter(owner_id=number(request.GET['owner']))
    if request.GET.get('status'):
        values = {text: value for value, text in Report.Status.choices}
        reports = reports.filter(status=values.get(request.GET['status']))
    start, end = parse_day(request.GET.get('start')), parse_day(request.GET.get('end'))
    if start:
        reports = reports.filter(end__gte=start)
    if end:
        reports = reports.filter(start__lte=end)
    reports = list(reports.order_by('owner__first_name', 'owner__last_name', 'owner_id', 'start', 'pk')[:MAX_REPORTS + 1])
    if len(reports) > MAX_REPORTS:
        return HttpResponse(f'Choose a shorter period or one intern. An export holds up to {MAX_REPORTS} reports.',
                            status=400, content_type='text/plain; charset=utf-8')
    excel = request.GET.get('format') == 'xlsx'
    if excel:
        body = render_xlsx(workbook(reports, layout))
        content_type, extension = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'xlsx'
    else:
        body = render_pdf(html=render_to_string('reporting/pdf/reports.html', {
            'title': title, 'layout': layout, 'generated': timezone.now(), 'start': start, 'end': end,
            'documents': [document(report) for report in reports] if layout == 'full' else [],
            'people': people(reports), 'show_hours': kind == 'daily',
        }))
        content_type, extension = 'application/pdf', 'pdf'
    record_event(actor=request.user, module=AuditEvent.Module.REPORTS, action=AuditEvent.Action.EXPORT,
                 description='Exported reports', new={'format': extension, 'report': title, 'count': len(reports)})
    response = HttpResponse(body, content_type=content_type)
    response['Content-Disposition'] = f'attachment; filename="{title.lower().replace(" ", "-")}.{extension}"'
    response['Cache-Control'] = 'private, no-store'
    return response


def document(report):
    return {
        'report': report, 'name': display_name(report.owner),
        'sections': [(label(report.kind, key), report.content[key]) for key in LABELS if report.content.get(key) not in ('', None)],
        'files': attached(report),
    }


def attached(report):
    ids = report.content.get('files', [])
    return [item.name for item in report.files.all() if item.pk in ids]


def workbook(reports, layout):
    if layout == 'counts':
        return [['Intern', *Report.Status.labels], *([group['name'], *(n for _, n in group['counts'])] for group in people(reports))]
    keys = [key for key in LABELS if any(report.content.get(key) not in ('', None) for report in reports)]
    kinds = {report.kind for report in reports}
    kind = kinds.pop() if len(kinds) == 1 else None
    rows = [['Intern', 'Report', 'Start', 'End', 'Status', *(label(kind, key) for key in keys), 'Attachments']]
    for report in reports:
        rows.append([
            display_name(report.owner), report.title, report.start.isoformat(), report.end.isoformat(),
            report.get_status_display(), *(report.content.get(key, '') for key in keys), ', '.join(attached(report)),
        ])
    return rows
