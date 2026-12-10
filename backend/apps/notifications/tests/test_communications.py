from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ..management.commands.process_email_queue import Command
from ..models import Announcement, EmailDelivery, Notification, NotificationRecipient


class CommunicationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.admin = user_model.objects.create_superuser(username='admin', email='admin@example.test')
        group = Group.objects.get_or_create(name='Intern')[0]
        cls.intern = user_model.objects.create_user(username='intern', email='intern@example.test')
        cls.other = user_model.objects.create_user(username='other', email='other@example.test')
        group.user_set.add(cls.intern, cls.other)

    def setUp(self):
        self.client.force_login(self.admin)
        self.inbox = reverse('notifications:home')
        self.compose = reverse('notifications:compose')

    def publish(self, kind):
        return self.client.post(self.compose, {
            'kind': kind, 'recipients': [self.intern.pk], 'title': 'Portal update',
            'message': 'Please review the training schedule.', 'email': 'on', 'intent': 'publish',
        })

    def test_direct_message_is_private_and_can_be_marked_read(self):
        self.assertRedirects(self.publish('direct'), self.inbox + '?tab=sent')
        for tab in ('inbox', 'announcements', 'sent', 'email'):
            self.assertEqual(self.client.get(self.inbox, {'tab': tab}).status_code, 200)
        receipt = NotificationRecipient.objects.get(user=self.intern)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(self.inbox), 'Portal update')
        self.assertEqual(self.client.post(self.inbox, {'action': 'read', 'pk': receipt.pk}).status_code, 404)
        self.assertEqual(self.client.get(self.inbox, {'tab': 'sent'}).status_code, 403)
        self.assertEqual(self.client.get(self.inbox, {'tab': 'email'}).status_code, 403)
        self.assertEqual(self.client.get(self.compose).status_code, 403)

        self.client.force_login(self.intern)
        self.assertContains(self.client.get(self.inbox, {'filter': 'unread'}), 'Portal update')
        self.client.post(self.inbox, {'action': 'read_all'})
        response = self.client.get(self.inbox, {'filter': 'unread'})
        self.assertFalse(response.context['notifications'].exists())
        self.assertEqual(response.context['unread_count'], 0)

    def test_announcement_follows_audience_and_publication_state(self):
        self.assertRedirects(self.publish('announcement'), self.inbox + '?tab=announcements')
        self.client.force_login(self.intern)
        self.assertContains(self.client.get(reverse('dashboard')), 'Portal update')
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse('dashboard')), 'Portal update')

        self.client.force_login(self.admin)
        self.client.post(self.inbox + '?tab=announcements', {
            'action': 'unpublish', 'pk': Announcement.objects.get().pk,
        })
        self.client.force_login(self.intern)
        self.assertNotContains(self.client.get(reverse('dashboard')), 'Portal update')
        self.assertNotContains(self.client.get(self.inbox), 'Portal update')
        self.assertEqual(EmailDelivery.objects.get().status, EmailDelivery.Status.CANCELLED)

    def test_weekly_reminder_does_not_duplicate_receipts(self):
        call_command('remind_weekly_reports')
        call_command('remind_weekly_reports')
        notification = Notification.objects.get(source='Reports')
        self.assertSetEqual(set(notification.recipients.values_list('user_id', flat=True)), {
            self.intern.pk, self.other.pk,
        })

    @patch('apps.notifications.management.commands.process_email_queue.send_mail')
    def test_email_worker_retries_and_records_acceptance(self, send_mail):
        send_mail.side_effect = [TimeoutError(), 1]
        self.publish('direct')
        worker = Command()
        self.assertTrue(worker.process_one())
        self.assertFalse(worker.process_one())
        delivery = EmailDelivery.objects.get()
        self.assertEqual(delivery.attempts, 1)
        self.assertEqual(delivery.last_error, 'TimeoutError')

        EmailDelivery.objects.update(next_attempt_at=timezone.now() - timedelta(minutes=1))
        self.assertTrue(worker.process_one())
        self.assertFalse(worker.process_one())
        delivery.refresh_from_db()
        self.assertEqual(delivery.attempts, 2)
        self.assertEqual(delivery.status, EmailDelivery.Status.SENT)
        self.assertIsNotNone(delivery.sent_at)
        self.assertEqual(send_mail.call_count, 2)
