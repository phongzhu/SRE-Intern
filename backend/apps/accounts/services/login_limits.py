"""Limit repeated failed sign-ins on every page that signs people in."""
from datetime import timedelta
from ipaddress import ip_address

from django.conf import settings
from django.contrib.auth import user_logged_in, user_login_failed
from django.core.exceptions import PermissionDenied, ValidationError
from django.dispatch import receiver
from django.utils import timezone
from django.utils.crypto import salted_hmac

from ..models import LoginFailure, User


def account_key(username):
    return salted_hmac('accounts.login_limits', username.casefold(), algorithm='sha256').hexdigest()


def client_address(request):
    # Nginx replaces X-Real-IP, so a visitor cannot choose it. The per-account
    # limit still applies if a deployment forgets to do that.
    for name in ('HTTP_X_REAL_IP', 'REMOTE_ADDR'):
        try:
            return str(ip_address(request.META.get(name, '').strip()))
        except ValueError:
            continue
    return None


def window_start():
    return timezone.now() - timedelta(minutes=settings.LOGIN_FAILURE_WINDOW_MINUTES)


def is_blocked(username, address):
    recent = LoginFailure.objects.filter(account_key=account_key(username), created_at__gt=window_start())
    return (
        recent.filter(address=address).count() >= settings.LOGIN_FAILURE_LIMIT
        or recent.count() >= settings.LOGIN_FAILURE_LIMIT_ALL_ADDRESSES
    )


class LoginLimitBackend:
    """Runs before the password check and stops it while an account is blocked.

    It never signs anyone in, so it has no get_user and ModelBackend owns the session.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if request is not None and username and is_blocked(username, client_address(request)):
            request.login_blocked = True
            raise PermissionDenied
        return None


class LoginLimitFormMixin:
    """Explain the wait instead of reporting a wrong password."""

    def get_invalid_login_error(self):
        if getattr(self.request, 'login_blocked', False):
            minutes = settings.LOGIN_FAILURE_WINDOW_MINUTES
            return ValidationError(
                f'Too many failed sign-in attempts. Wait {minutes} minutes, then try again.', code='blocked',
            )
        return super().get_invalid_login_error()


@receiver(user_login_failed)
def record_failure(sender, credentials, request, **kwargs):
    username = credentials.get(User.USERNAME_FIELD)
    # Blocked attempts are not counted, so retrying does not extend the wait.
    if request is None or not username or getattr(request, 'login_blocked', False):
        return
    LoginFailure.objects.filter(created_at__lte=window_start()).delete()
    LoginFailure.objects.create(
        account_key=account_key(username), address=client_address(request), created_at=timezone.now(),
    )


@receiver(user_logged_in)
def clear_failures(sender, request, user, **kwargs):
    if request is not None:
        LoginFailure.objects.filter(
            account_key=account_key(user.get_username()), address=client_address(request),
        ).delete()
