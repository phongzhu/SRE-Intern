from django.db.models import Q

from apps.accounts.models import User


def get_workspace_branding():
    """Return the active portal administrator whose settings define workspace branding."""
    return (
        User.objects.filter(is_active=True)
        .filter(Q(is_superuser=True) | Q(groups__name='Admin'))
        .distinct()
        .order_by('-is_superuser', 'pk')
        .first()
    )
