from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import reverse
from django.views.generic import RedirectView

from ..permissions import report_role


@login_required
def home(request):
    report_role(request.user)
    return render(request, 'reporting/workspace.html')


class SectionRedirect(RedirectView):
    """Keep links to the earlier report pages working, including those in old notifications."""

    section = ''

    def get_redirect_url(self, *args, **kwargs):
        return f"{reverse('reporting:home')}#{self.section}"
