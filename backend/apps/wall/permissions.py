from apps.accounts.roles import ADMIN, INTERN, MENTOR
from apps.common.permissions import is_portal_admin


def wall_role(user):
    """Matches the role shown by the Freedom Wall template."""
    if is_portal_admin(user):
        return ADMIN
    return MENTOR if user.groups.filter(name=MENTOR).exists() else INTERN
