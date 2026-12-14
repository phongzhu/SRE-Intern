from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditEvent

from .models import Task


class TaskAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def account(name, role):
            user = User.objects.create_user(name, email=f'{name}@example.test')
            user.groups.add(Group.objects.get_or_create(name=role)[0])
            return user

        cls.admin = account('task-admin', 'Admin')
        cls.mentor = account('task-mentor', 'Mentor')
        cls.intern = account('task-intern', 'Intern')
        cls.other = account('other-intern', 'Intern')
        cls.intern.mentor = cls.mentor
        cls.intern.save(update_fields=['mentor'])

    def assignment(self, intern):
        return {
            'interns': [intern.pk], 'confirm_unscheduled': 'on', 'title': 'Review logs', 'kind': 'regular',
            'priority': 'normal', 'work_date': timezone.localdate().isoformat(),
        }

    def test_admin_assigns_to_any_intern(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(reverse('tasks:assign'), self.assignment(self.other)), reverse('tasks:home'))
        self.assertEqual(Task.objects.get().intern, self.other)

    def test_mentor_scope_and_intern_self_service(self):
        url = reverse('tasks:home')
        self.client.force_login(self.mentor)
        assign = reverse('tasks:assign')
        response = self.client.post(assign, self.assignment(self.other))
        self.assertEqual(response.status_code, 200)
        self.assertIn('interns', response.context['form'].errors)
        self.assertFalse(Task.objects.exists())
        self.assertRedirects(self.client.post(assign, self.assignment(self.intern)), url)
        task = Task.objects.get()
        update = reverse('tasks:update_status', args=(task.pk,))
        self.assertEqual(self.client.post(update, {'status': 'completed'}).status_code, 403)

        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(url), task.title)
        self.assertEqual(self.client.post(update, {'status': 'completed'}).status_code, 404)

        self.client.force_login(self.intern)
        self.assertRedirects(self.client.post(update, {'status': 'completed'}), reverse('tasks:detail', args=(task.pk,)))
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.COMPLETED)
        self.assertIsNotNone(task.completed_at)
        activity = self.assignment(self.other)
        activity['title'] = 'Unexpected investigation'
        response = self.client.post(reverse('tasks:log'), activity)
        recorded = Task.objects.get(title=activity['title'])
        self.assertEqual(recorded.intern, self.intern)
        self.assertEqual(recorded.kind, Task.Kind.AD_HOC)
        self.assertEqual(recorded.status, Task.Status.PENDING)
        self.assertRedirects(response, reverse('tasks:detail', args=(recorded.pk,)))
        self.assertEqual(AuditEvent.objects.filter(module=AuditEvent.Module.TASKS).count(), 3)

    def test_assignment_preview_and_daily_snapshot(self):
        self.client.force_login(self.admin)
        url = reverse('tasks:assign')
        calendar = self.client.get(reverse('tasks:availability'), {
            'intern': self.intern.pk, 'work_date': timezone.localdate().isoformat(),
        })
        self.assertEqual(calendar.json()['rows'][0]['availability'], 'Unconfigured')
        data = self.assignment(self.intern)
        data.pop('confirm_unscheduled')
        response = self.client.post(url, data)
        self.assertContains(response, 'Unconfigured')
        self.assertFalse(Task.objects.exists())
        self.client.post(url, {**data, 'confirm_unscheduled': 'on'})
        task = Task.objects.get()
        self.client.force_login(self.intern)
        daily = reverse('reporting:daily')
        self.assertContains(self.client.get(daily), task.title)
        self.client.post(daily, {'notes': 'Plan'})
        self.client.post(reverse('tasks:update_status', args=(task.pk,)), {
            'status': 'completed', 'completion_notes': 'Logs reviewed',
        })
        self.assertContains(self.client.get(daily, {'kind': 'eod'}), 'Logs reviewed')
        self.client.post(daily + '?kind=eod', {'notes': 'Done'})

        from apps.reporting.models import DailyReport
        from apps.reporting.services.daily import weekly_accomplishments
        before = DailyReport.objects.get(kind='sod')
        after = DailyReport.objects.get(kind='eod')
        self.assertEqual(before.task_snapshot[0]['status'], 'pending')
        self.assertEqual(after.task_snapshot[0]['status'], 'completed')
        self.assertEqual([row['id'] for row in weekly_accomplishments(self.intern, after.date, after.date)], [task.pk])
        pdf = self.client.get(reverse('reporting:daily_pdf', args=(after.pk,)))
        self.assertTrue(pdf.content.startswith(b'%PDF-'))
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('reporting:daily_detail', args=(after.pk,))).status_code, 404)
