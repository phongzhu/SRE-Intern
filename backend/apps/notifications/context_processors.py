from .selectors.inbox import inbox


def notification_bell(request):
    if not request.user.is_authenticated:
        return {}
    notifications = inbox(request.user)
    return {
        'bell_unread_count': notifications.filter(read_at__isnull=True).count(),
        'bell_notifications': notifications[:5],
    }
