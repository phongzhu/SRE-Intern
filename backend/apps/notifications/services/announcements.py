from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import Announcement, EmailDelivery, Notification
from .notifications import deliver


@transaction.atomic
def save_announcement(*, data, sender, publish, announcement=None):
    if announcement is None:
        notification = Notification.objects.create(
            title=data['title'], message=data['message'], sender=sender,
            source='Announcements', kind=Notification.Kind.ANNOUNCEMENT,
        )
        announcement = Announcement.objects.create(notification=notification)
    else:
        announcement = Announcement.objects.select_for_update().select_related('notification').get(pk=announcement.pk)
        if announcement.status == Announcement.Status.ARCHIVED:
            raise ValidationError('This announcement has been archived.')
        announcement.notification.title = data['title']
        announcement.notification.message = data['message']
        announcement.notification.save(update_fields=('title', 'message'))
    announcement.audience.set(data['recipients'])
    announcement.email = data['email']
    announcement.pinned = data['pinned']
    announcement.expires_at = data['expires_at']
    announcement.save()
    set_publication(announcement, Announcement.Status.PUBLISHED if publish else Announcement.Status.DRAFT)


def set_publication(announcement, status):
    announcement.status = status
    deliveries = EmailDelivery.objects.filter(recipient__notification=announcement.notification)
    audience = announcement.audience.filter(is_active=True)
    if status == Announcement.Status.PUBLISHED:
        now = timezone.now()
        announcement.published_at = now
        deliver(announcement.notification, audience, email=announcement.email)
        if announcement.email:
            deliveries.filter(status=EmailDelivery.Status.QUEUED).exclude(
                recipient__user__in=audience,
            ).update(status=EmailDelivery.Status.CANCELLED)
            deliveries.filter(
                status=EmailDelivery.Status.CANCELLED, recipient__user__in=audience,
            ).update(status=EmailDelivery.Status.QUEUED, next_attempt_at=now)
        else:
            deliveries.filter(status=EmailDelivery.Status.QUEUED).update(status=EmailDelivery.Status.CANCELLED)
    else:
        deliveries.filter(status=EmailDelivery.Status.QUEUED).update(status=EmailDelivery.Status.CANCELLED)
    announcement.save(update_fields=('status', 'published_at'))
