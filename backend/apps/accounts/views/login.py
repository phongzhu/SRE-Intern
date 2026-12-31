from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.urls import reverse

from apps.accounts.services.login_limits import LoginLimitFormMixin
from apps.notifications.services.notifications import active_interns, administrators, notify


class PortalLoginForm(LoginLimitFormMixin, AuthenticationForm):
    pass


class PortalLoginView(LoginView):
    authentication_form = PortalLoginForm

    @transaction.atomic
    def form_valid(self, form):
        user = form.get_user()
        first_login = get_user_model().objects.select_for_update().filter(
            pk=user.pk, last_login__isnull=True,
        ).exists()
        response = super().form_valid(form)
        if first_login and active_interns().filter(pk=user.pk).exists():
            notify(
                users=administrators(), title='Intern signed in for the first time',
                message=f'{user.get_full_name() or user.username} completed their first sign-in.',
                source='Accounts', target_url=reverse('accounts:home'),
            )
        return response

    def form_invalid(self, form):
        blocked = form.has_error('__all__', code='blocked')
        return self.render_to_response(
            self.get_context_data(form=form, blocked=blocked), status=429 if blocked else 200,
        )
