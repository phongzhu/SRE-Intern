from django.contrib.auth import get_user_model
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.urls import reverse

from apps.notifications.services.notifications import active_interns, administrators, notify


class PortalLoginView(LoginView):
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
