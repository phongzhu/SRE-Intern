from apps.accounts.roles import INTERN, MENTOR

from .permissions import is_portal_admin


def portal_access(request):
    user = request.user
    admin = is_portal_admin(user)
    roles = set(user.groups.values_list('name', flat=True)) if user.is_authenticated and not admin else set()
    return {
        'is_portal_admin': admin,
        'can_access_tasks': admin or bool(roles.intersection({INTERN, MENTOR})),
        'task_alerts_enabled': INTERN in roles and MENTOR not in roles,
        'mentor_only': MENTOR in roles and INTERN not in roles,
    }
