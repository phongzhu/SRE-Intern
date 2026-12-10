from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q

from ..models import EmailDelivery, Notification, NotificationRecipient


def administrators():
    return get_user_model().objects.filter(is_active=True).filter(
        Q(is_superuser=True) | Q(groups__name='Admin'),
    ).distinct()


def active_interns():
    return get_user_model().objects.filter(
        is_active=True, groups__name='Intern', is_superuser=False,
    ).exclude(groups__name='Admin')


def deliver(notification, users, *, email=False):
    for user in {user.pk: user for user in users}.values():
        recipient, _ = NotificationRecipient.objects.get_or_create(
            notification=notification, user=user,
        )
        if email and user.email:
            EmailDelivery.objects.get_or_create(recipient=recipient, defaults={'address': user.email})


@transaction.atomic
def notify(*, users, title, message, source='Portal', target_url='', sender=None,
           kind=Notification.Kind.SYSTEM, email=False, event_key=None):
    users = list(users)
    if users:
        values = dict(title=title, message=message, source=source, target_url=target_url, sender=sender, kind=kind)
        if event_key:
            notification, _ = Notification.objects.get_or_create(event_key=event_key, defaults=values)
        else:
            notification = Notification.objects.create(**values)
        deliver(notification, users, email=email)
        return notification
