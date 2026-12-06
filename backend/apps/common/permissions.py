from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

def is_portal_admin(user):
    return user.is_authenticated and user.is_active and (
        user.is_superuser or user.groups.filter(name='Admin').exists()
    )

def portal_admin_required(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not is_portal_admin(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped
