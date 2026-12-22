from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.accounts.roles import INTERN
from apps.tasks.selectors import visible_tasks

from ..forms.reports import ATTACHMENT_EXTENSIONS, CATEGORIES, SHIFTS, UPLOAD_EXTENSIONS, file_error, form_class
from ..models import Report, ReportFile
from ..permissions import report_role
from ..selectors.reports import (
    display_name, file_ids, recent_feedback, report_people, serialize_detail, serialize_report, visible_reports,
)
from ..services.daily import task_activity
from ..services.reports import is_day_off, review_report, save_report


def error(message, status=400):
    return JsonResponse({'error': message}, status=status)


def number(value):
    value = value or ''
    return int(value) if value.isascii() and value.isdecimal() and len(value) < 19 else None


def detail_response(user, report):
    report = Report.objects.select_related('owner').get(pk=report.pk)
    return JsonResponse({'report': serialize_detail(report, include_revision=report.owner_id == user.pk)})


@login_required
@require_safe
@never_cache
def data(request):
    user = request.user
    role = report_role(user)
    reports = visible_reports(user, role).prefetch_related('files')
    rows = [serialize_report(report) for report in reports]
    active = {person.pk: person for person in report_people(user, role)}
    # Former interns stay listed while they still have reports, but are not counted as missing.
    everyone = {**{report.owner_id: report.owner for report in reports}, **active}
    today = timezone.localdate()
    return JsonResponse({
        'role': role, 'today': today.isoformat(), 'rows': rows, 'me': str(user.pk),
        'people': [
            {'id': str(pk), 'name': display_name(person), 'active': pk in active} for pk, person in everyone.items()
        ],
        'categories': CATEGORIES, 'shifts': SHIFTS,
        'accept': {'upload': UPLOAD_EXTENSIONS, 'attachment': ATTACHMENT_EXTENSIONS},
        'tasks': list(dict.fromkeys(visible_tasks(user, 'intern').values_list('title', flat=True)[:100])) if role == INTERN else [],
        'feedback': recent_feedback(user) if role == INTERN else [],
        'dayOff': role == INTERN and is_day_off(user, today),
    })


@login_required
@require_safe
@never_cache
def detail(request, pk):
    report = get_object_or_404(visible_reports(request.user, report_role(request.user)), pk=pk)
    return detail_response(request.user, report)


@login_required
@require_safe
@never_cache
def tasks(request):
    if report_role(request.user) != INTERN:
        raise PermissionDenied
    day = parse_day(request.GET.get('date'))
    if day is None:
        return error('Choose a valid date.')
    return JsonResponse({'text': task_activity(request.user, day)})


def parse_day(value):
    try:
        return parse_date(value or '')
    except ValueError:
        return None


@login_required
@require_POST
def save(request):
    if report_role(request.user) != INTERN:
        raise PermissionDenied
    report = None
    if request.POST.get('id'):
        report = get_object_or_404(Report, pk=number(request.POST['id']), owner=request.user)
        kind, upload = report.kind, bool(report.content.get('upload'))
    else:
        kind, upload = request.POST.get('type'), request.POST.get('upload') == 'true'
        if kind not in Report.Kind.values:
            return error('Choose a report type.')
    draft = request.POST.get('intent') != 'submit'
    form = form_class(kind, upload)(request.POST, draft=draft)
    if not form.is_valid():
        field, messages = next(iter(form.errors.items()))
        return JsonResponse({'error': f'{field.capitalize()}: {messages[0]}', 'field': field}, status=400)
    uploads = request.FILES.getlist('attachment')
    wanted = [value for value in map(number, request.POST.getlist('keep')) if value is not None]
    keep = list(report.files.filter(pk__in=wanted).values_list('pk', flat=True)) if report else []
    message = file_error(uploads, keep, upload=upload and kind == Report.Kind.TECHNICAL, draft=draft)
    if message:
        return error(message)
    try:
        report = save_report(intern=request.user, kind=kind, form=form, draft=draft, uploads=uploads, keep=keep,
                             report=report, version=number(request.POST.get('version')))
    except ValidationError as problem:
        return error(problem.messages[0], 409)
    return detail_response(request.user, report)


@login_required
@require_POST
def review(request, pk):
    role = report_role(request.user)
    if role == INTERN:
        raise PermissionDenied
    report = get_object_or_404(visible_reports(request.user, role), pk=pk)
    if report.owner_id == request.user.pk:
        raise PermissionDenied
    try:
        report = review_report(
            report=report, reviewer=request.user, role=role, action=request.POST.get('action'),
            feedback=request.POST.get('feedback', ''), version=number(request.POST.get('version')),
        )
    except ValidationError as problem:
        return error(problem.messages[0], 409)
    return detail_response(request.user, report)


@login_required
@require_safe
def attachment(request, pk):
    reports = visible_reports(request.user, report_role(request.user))
    item = get_object_or_404(ReportFile.objects.select_related('report'), pk=pk, report__in=reports)
    # Files added to an unsent revision stay private to the author.
    own = item.report.owner_id == request.user.pk
    if item.pk not in file_ids(item.report, item.report.events.all(), include_revision=own):
        raise Http404
    try:
        stream = item.file.open('rb')
    except FileNotFoundError as missing:
        raise Http404 from missing
    response = FileResponse(stream, as_attachment=True, filename=item.name, content_type='application/octet-stream')
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
