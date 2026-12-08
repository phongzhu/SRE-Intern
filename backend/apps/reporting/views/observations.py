import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.common.permissions import is_portal_admin
from ..forms import ObservationForm, ReviewForm
from ..models import Observation, ReviewStatus
from ..permissions import require_intern, require_report_access
from ..selectors import observation_queryset
from ..services import review_observation, revise_observation


@login_required
def observation_create(request):
    require_intern(request.user)
    form = ObservationForm(request.POST or None, request.FILES or None, intern=request.user)
    if request.method == 'POST' and form.is_valid():
        observation = form.save(commit=False)
        observation.intern = request.user
        observation.save()
        messages.success(request, 'Your observation was submitted for review.')
        return redirect('reporting:observation_detail', pk=observation.pk)
    return render(request, 'reporting/observation_form.html', {'form': form, 'page_title': 'Record an observation'})


@login_required
def observation_detail(request, pk):
    administrator = is_portal_admin(request.user)
    observation = get_object_or_404(observation_queryset(administrator=administrator, user=request.user), pk=pk)
    review_form = ReviewForm(request.POST or None) if administrator else None
    revision_form = ObservationForm(request.POST or None, request.FILES or None, instance=observation, intern=request.user) if not administrator and observation.status == ReviewStatus.REVISION else None
    if request.method == 'POST':
        if administrator:
            if review_form.is_valid():
                try:
                    review_observation(observation=observation, reviewer=request.user, **review_form.cleaned_data)
                except ValidationError as error:
                    review_form.add_error(None, error.message)
                else:
                    messages.success(request, 'Observation review saved.')
                    return redirect('reporting:observation_detail', pk=observation.pk)
        elif revision_form and revision_form.is_valid():
            revise_observation(observation=observation, intern=request.user, cleaned_data=revision_form.cleaned_data)
            messages.success(request, 'Your revised observation was submitted for review.')
            return redirect('reporting:observation_detail', pk=observation.pk)
        else:
            raise PermissionDenied
    return render(request, 'reporting/observation_detail.html', {
        'observation': observation,
        'is_admin_view': administrator,
        'review_form': review_form,
        'revision_form': revision_form,
        'revisions': observation.revisions.all(),
        'review_events': observation.review_events.select_related('reviewer').all(),
    })


@login_required
def observation_evidence(request, pk):
    administrator = is_portal_admin(request.user)
    observation = get_object_or_404(observation_queryset(administrator=administrator, user=request.user), pk=pk)
    if not observation.evidence:
        raise PermissionDenied
    evidence = observation.evidence.open('rb')
    content_type = mimetypes.guess_type(observation.evidence.name)[0] or 'application/octet-stream'
    response = FileResponse(evidence, content_type=content_type)
    response['Content-Disposition'] = 'inline'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response
