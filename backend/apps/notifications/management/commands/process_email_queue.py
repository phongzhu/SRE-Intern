from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.notifications.models import EmailDelivery
from apps.notifications.selectors.inbox import inbox
from apps.notifications.services.notifications import administrators, notify


class Command(BaseCommand):
    help = 'Process due portal emails using the configured SMTP backend.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=50)

    def handle(self, *args, **options):
        if settings.EMAIL_BACKEND != 'django.core.mail.backends.smtp.EmailBackend':
            raise CommandError('Configure the SMTP backend before processing email deliveries.')
        processed = 0
        for _ in range(options['limit']):
            if not self.process_one():
                break
            processed += 1
        self.stdout.write(f'Processed {processed} email deliveries.')

    @transaction.atomic
    def process_one(self):
        now = timezone.now()
        delivery = EmailDelivery.objects.select_for_update(skip_locked=True, of=('self',)).filter(
            status=EmailDelivery.Status.QUEUED, next_attempt_at__lte=now,
        ).select_related('recipient__notification', 'recipient__user').order_by('next_attempt_at', 'pk').first()
        if delivery is None:
            return False
        recipient = delivery.recipient
        if not recipient.user.is_active or not inbox(recipient.user).filter(pk=recipient.pk).exists():
            delivery.status = EmailDelivery.Status.CANCELLED
            delivery.save(update_fields=('status',))
            return True

        delivery.attempts += 1
        delivery.last_attempt_at = now
        try:
            accepted = send_mail(
                ' '.join(recipient.notification.title.splitlines()), recipient.notification.message,
                None, [delivery.address],
            )
            if accepted != 1:
                raise SMTPException('The SMTP backend did not accept the message.')
        except (SMTPException, OSError, ValueError) as error:
            delivery.last_error = type(error).__name__
            if delivery.attempts >= 3:
                delivery.status = EmailDelivery.Status.FAILED
                notify(
                    users=administrators(), title='Email delivery failed',
                    message=f'Delivery for “{recipient.notification.title}” failed after {delivery.attempts} attempts.',
                    source='Email Delivery', target_url=f"{reverse('notifications:home')}?tab=email",
                )
            else:
                delivery.next_attempt_at = now + timedelta(minutes=5 * delivery.attempts)
        else:
            delivery.sent_at = timezone.now()
            delivery.status = EmailDelivery.Status.SENT
            delivery.last_error = ''
        delivery.save()
        return True
