from .permissions import is_portal_admin

def portal_access(request):
    return {'is_portal_admin': is_portal_admin(request.user)}
