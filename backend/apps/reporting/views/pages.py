from datetime import date

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import redirect, render

from apps.accounts.roles import MENTOR
from apps.common.permissions import is_portal_admin
from ..forms import ExportForm
from ..permissions import is_intern
from ..selectors import (
    filter_observations,
    filter_weekly_reports,
    intern_queryset,
    observation_queryset,
    overview_metrics,
    weekly_report_queryset,
)


def _parse_date(value):
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


@login_required
def home(request):
    administrator = is_portal_admin(request.user)
    if not administrator:
        if not is_intern(request.user) and request.user.groups.filter(name=MENTOR).exists():
            return redirect('reporting:daily')
        observations = observation_queryset(administrator=False, user=request.user)[:5]
        reports = weekly_report_queryset(administrator=False, user=request.user)[:8]
        return render(request, 'reporting/intern/home.html', {
            'observations': observations,
            'reports': reports,
            'can_submit': is_intern(request.user),
        })

    tabs = {'overview', 'observations', 'weekly', 'exports'}
    active_tab = request.GET.get('tab', 'overview')
    if active_tab not in tabs:
        active_tab = 'overview'
    pagination_params = request.GET.copy()
    pagination_params.pop('page', None)
    context = {'active_tab': active_tab, 'interns': intern_queryset(), 'pagination_query': pagination_params.urlencode()}
    if active_tab == 'overview':
        context.update(overview_metrics())
    elif active_tab == 'observations':
        observations = observation_queryset(administrator=True)
        start_date = _parse_date(request.GET.get('start'))
        end_date = _parse_date(request.GET.get('end'))
        context.update({
            'observations': Paginator(filter_observations(
                observations,
                query=request.GET.get('q', '').strip(),
                intern_id=request.GET.get('intern', ''),
                service=request.GET.get('service', '').strip(),
                status=request.GET.get('status', ''),
                start_date=start_date,
                end_date=end_date,
            ), 20).get_page(request.GET.get('page')),
            'query': request.GET.get('q', ''),
            'intern_filter': request.GET.get('intern', ''),
            'service_filter': request.GET.get('service', ''),
            'status_filter': request.GET.get('status', ''),
            'start_date': start_date,
            'end_date': end_date,
        })
    elif active_tab == 'weekly':
        start_date = _parse_date(request.GET.get('week'))
        reports = filter_weekly_reports(
            weekly_report_queryset(administrator=True),
            query=request.GET.get('q', '').strip(),
            status=request.GET.get('status', ''),
            week_start=start_date,
        )
        context.update({
            'reports': Paginator(reports, 20).get_page(request.GET.get('page')),
            'query': request.GET.get('q', ''),
            'status_filter': request.GET.get('status', ''),
            'week_filter': start_date,
            'missing_interns': overview_metrics()['missing_interns'],
        })
    else:
        context['export_form'] = ExportForm()
    return render(request, 'reporting/admin/home.html', context)
