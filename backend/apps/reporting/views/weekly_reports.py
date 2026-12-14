from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.common.permissions import is_portal_admin
from ..forms import ReviewForm, WeeklyReportForm
from ..models import ReviewStatus, WeeklyReport
from ..permissions import require_intern
from ..selectors import weekly_report_queryset
from ..services.daily import weekly_accomplishments
from ..services import notify_weekly_submission, review_weekly_report, revise_weekly_report


@login_required
def weekly_report_create(request):
    require_intern(request.user)
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    existing = WeeklyReport.objects.filter(intern=request.user, week_start=week_start).first()
    if existing:
        messages.info(request, 'You already have a report for the current week.')
        return redirect('reporting:weekly_detail', pk=existing.pk)
    form = WeeklyReportForm(
        request.POST or None,
        instance=WeeklyReport(intern=request.user),
        initial={'week_start': week_start, 'week_end': week_start + timedelta(days=4)},
    )
    if request.method == 'POST' and form.is_valid():
        report = form.save(commit=False)
        report.intern = request.user
        with transaction.atomic():
            report.save()
            notify_weekly_submission(report)
        messages.success(request, 'Your weekly report was submitted for review.')
        return redirect('reporting:weekly_detail', pk=report.pk)
    return render(request, 'reporting/weekly_form.html', {
        'form': form, 'page_title': 'Submit weekly report',
        'daily_accomplishments': weekly_accomplishments(request.user, week_start, week_start + timedelta(days=4)),
    })


@login_required
def weekly_report_detail(request, pk):
    administrator = is_portal_admin(request.user)
    report = get_object_or_404(weekly_report_queryset(administrator=administrator, user=request.user), pk=pk)
    review_form = ReviewForm(request.POST or None) if administrator else None
    revision_form = WeeklyReportForm(request.POST or None, instance=report) if not administrator and report.status == ReviewStatus.REVISION else None
    if request.method == 'POST':
        if administrator:
            if review_form.is_valid():
                try:
                    review_weekly_report(report=report, reviewer=request.user, **review_form.cleaned_data)
                except ValidationError as error:
                    review_form.add_error(None, error.message)
                else:
                    messages.success(request, 'Report review saved.')
                    return redirect('reporting:weekly_detail', pk=report.pk)
        elif revision_form and revision_form.is_valid():
            with transaction.atomic():
                revised = revise_weekly_report(report=report, intern=request.user, cleaned_data=revision_form.cleaned_data)
                notify_weekly_submission(revised)
            messages.success(request, 'Your revised report was submitted for review.')
            return redirect('reporting:weekly_detail', pk=report.pk)
        else:
            raise PermissionDenied
    observations = report.intern.observations.filter(
        observed_at__date__gte=report.week_start,
        observed_at__date__lte=report.week_end,
    ).order_by('-observed_at')
    return render(request, 'reporting/weekly_detail.html', {
        'report': report,
        'daily_accomplishments': weekly_accomplishments(report.intern, report.week_start, report.week_end),
        'is_admin_view': administrator,
        'review_form': review_form,
        'revision_form': revision_form,
        'observations': observations,
        'review_events': report.review_events.select_related('reviewer').all(),
    })


@login_required
def weekly_report_history(request, pk):
    administrator = is_portal_admin(request.user)
    report = get_object_or_404(weekly_report_queryset(administrator=administrator, user=request.user), pk=pk)
    return render(request, 'reporting/weekly_history.html', {
        'report': report,
        'revisions': report.revisions.all(),
        'review_events': report.review_events.select_related('reviewer').all(),
    })
