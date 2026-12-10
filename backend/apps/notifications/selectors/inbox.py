from django.db.models import Q
from django.utils import timezone

from ..models import Announcement, Notification, NotificationRecipient


def published_announcements(user, *, administrator=False):
    announcements = Announcement.objects.filter(status=Announcement.Status.PUBLISHED)
    if not administrator:
        announcements = announcements.filter(audience=user)
    return announcements.filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())).select_related(
        'notification__sender',
    ).order_by('-pinned', '-published_at', '-pk')


def inbox(user):
    return NotificationRecipient.objects.filter(user=user).filter(
        ~Q(notification__kind=Notification.Kind.ANNOUNCEMENT)
        | Q(notification__announcement__in=published_announcements(user)),
    ).select_related('notification').order_by('-notification__created_at', '-pk')
