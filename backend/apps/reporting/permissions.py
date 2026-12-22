from django.core.exceptions import PermissionDenied

from apps.accounts.roles import INTERN, MENTOR
from apps.common.permissions import is_portal_admin


def is_intern(user):
    return user.is_authenticated and user.is_active and user.groups.filter(name='Intern').exists()


def require_intern(user):
    if not is_intern(user):
        raise PermissionDenied


def report_role(user):
    """Admins and mentors review reports. Interns write them."""
    if is_portal_admin(user):
        return 'Admin'
    roles = set(user.groups.values_list('name', flat=True))
    for role in (MENTOR, INTERN):
        if role in roles:
            return role
    raise PermissionDenied
