from django.core.exceptions import PermissionDenied

from apps.common.permissions import is_portal_admin


def is_intern(user):
    return user.is_authenticated and user.is_active and user.groups.filter(name='Intern').exists()


def require_intern(user):
    if not is_intern(user):
        raise PermissionDenied


def require_report_access(user, owner_id):
    if not (is_portal_admin(user) or (is_intern(user) and user.pk == owner_id)):
        raise PermissionDenied
