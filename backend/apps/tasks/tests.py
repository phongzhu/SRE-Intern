from tempfile import TemporaryDirectory

from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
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
            'interns': [intern.pk], 'confirm_unscheduled': 'on', 'title': 'Review logs', 'kind': '',
            'priority': 'normal', 'work_date': timezone.localdate().isoformat(),
        }

    def test_progress_attachments_are_private_and_validated_together(self):
        task = Task.objects.create(title='Checks', intern=self.intern, work_date=timezone.localdate())
        update = reverse('tasks:update_status', args=[task.pk])
        self.client.force_login(self.intern)
        with TemporaryDirectory() as media, self.settings(MEDIA_ROOT=media):
            for invalid in [SimpleUploadedFile('test.exe', b'bad'), SimpleUploadedFile('large.pdf', b'x' * (9 * 1024 * 1024))]:
                response = self.client.post(update, {'status': task.status, 'attachments': [
                    SimpleUploadedFile('notes.txt', b'notes'), invalid,
                ]})
                self.assertIn('attachments', response.context['form'].errors)
                self.assertFalse(task.activity.exists())
            response = self.client.post(update, {'status': task.status, 'attachments': [
                SimpleUploadedFile('notes.txt', b'notes'), SimpleUploadedFile('photo.jpg', b'photo'),
            ]}, follow=True)
            self.assertContains(response, 'notes.txt')
            self.assertContains(response, 'photo.jpg')
            attachments = task.activity.get().attachments
            self.assertEqual(attachments.count(), 2)
            url = reverse('tasks:attachment', args=[attachments.get(filename='notes.txt').pk])
            for viewer in (self.intern, self.mentor, self.admin):
                self.client.force_login(viewer)
                download = self.client.get(url)
                self.assertEqual(b''.join(download.streaming_content), b'notes')
                self.assertIn('attachment', download['Content-Disposition'])
            self.client.force_login(self.other)
            self.assertEqual(self.client.get(url).status_code, 404)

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
        self.assertEqual(recorded.source_label, 'Self-recorded')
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

    def test_workload_shows_only_selected_visible_open_tasks(self):
        url = reverse('tasks:workload')
        for intern, title, status in [
            (self.intern, 'Open issue', Task.Status.PENDING),
            (self.intern, 'Closed issue', Task.Status.COMPLETED),
            (self.other, 'Other issue', Task.Status.IN_PROGRESS),
        ]:
            Task.objects.create(intern=intern, title=title, status=status, work_date=timezone.localdate())
        both = {'interns': [self.intern.pk, self.other.pk]}
        self.client.force_login(self.mentor)
        response = self.client.get(url, both)
        self.assertContains(response, 'Open issue')
        self.assertNotContains(response, 'Closed issue')
        self.assertNotContains(response, 'Other issue')
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(url, both), 'Other issue')
        self.assertNotContains(self.client.get(url, {'interns': self.intern.pk}), 'Other issue')
        self.client.force_login(self.intern)
        self.assertEqual(self.client.get(url, both).status_code, 403)

    def test_dates_and_independent_subtask_progress(self):
        self.client.force_login(self.admin)
        url = reverse('tasks:assign')
        data = {**self.assignment(self.intern), 'interns': [self.intern.pk, self.other.pk],
                'work_date': '2026-12-15', 'start_date': '2026-12-17', 'due_date': '2026-12-18',
                'subtasks': 'Read notes\nCheck logs'}
        self.assertContains(self.client.post(url, {**data, 'start_date': '2026-12-14'}), 'cannot be before')
        self.assertContains(self.client.post(url, {**data, 'due_date': '2026-12-16'}), 'cannot be before')
        self.assertRedirects(self.client.post(url, data), reverse('tasks:home'))
        task = Task.objects.get(intern=self.intern)
        self.assertEqual(task.start_date.isoformat(), '2026-12-17')
        self.client.force_login(self.intern)
        detail = reverse('tasks:detail', args=[task.pk])
        self.assertContains(self.client.get(detail), 'Read notes')
        self.assertRedirects(self.client.post(reverse('tasks:update_status', args=[task.pk]), {
            'status': 'pending', 'finished': ['Read notes'],
        }), detail)
        task.refresh_from_db()
        self.assertEqual(task.finished_subtasks, 1)
        listing = self.client.get(reverse('tasks:home'), {'q': task.title})
        self.assertContains(listing, '1/2 subtasks')
        self.assertContains(listing, f'aria-controls="subtasks-{task.pk}"')
        self.assertContains(listing, f'id="subtasks-{task.pk}" class="subtask-panel" hidden')
        self.assertContains(listing, '<span>Read notes</span>')
        self.assertContains(listing, '<span>Check logs</span>')
        self.assertEqual(Task.objects.get(intern=self.other).finished_subtasks, 0)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(reverse('tasks:edit', args=[task.pk]), {
            **data, 'subtasks': 'Check logs\nRead notes\nReview findings',
        }), detail)
        task.refresh_from_db()
        self.assertTrue(task.subtasks[1]['done'])
        self.assertNotContains(self.client.get(detail), 'Priority')

    def test_task_times_and_action_labels(self):
        self.client.force_login(self.admin)
        url = reverse('tasks:assign')
        data = {**self.assignment(self.intern), 'work_date': '2026-12-15', 'start_date': '2026-12-16',
                'start_time': '22:00', 'end_time': '06:00'}
        self.assertContains(self.client.post(url, data), 'Choose an end date')
        self.assertContains(self.client.post(url, {**data, 'due_date': data['start_date']}), 'after start time')
        self.assertRedirects(self.client.post(url, {**data, 'due_date': '2026-12-17'}), reverse('tasks:home'))
        task = Task.objects.get()
        home = self.client.get(reverse('tasks:home'))
        for text in ('10:00 PM', '6:00 AM', '<span>View</span>', '<span>Edit</span>'):
            self.assertContains(home, text)
        edit = self.client.get(reverse('tasks:edit', args=[task.pk]))
        self.assertContains(edit, 'value="22:00"')
        self.assertContains(edit, 'value="06:00"')

    def test_dashboard_and_alerts_are_personal(self):
        self.client.force_login(self.mentor)
        self.client.post(reverse('tasks:assign'), self.assignment(self.intern))
        task = Task.objects.get()
        url = reverse('tasks:alerts')
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse('dashboard')), task.title)
        self.assertEqual(self.client.get(url).json()['alerts'], [])
        self.client.force_login(self.intern)
        self.assertContains(self.client.get(reverse('dashboard')), task.title)
        response = self.client.get(url, {'dashboard': '1'}).json()
        self.assertEqual(len(response['alerts']), 1)
        self.assertEqual(response['alerts'][0]['url'], reverse('tasks:detail', args=[task.pk]))
        self.assertIn(task.title, response['bell'])
        self.assertIn('data-task-status="pending"', response['preview'])
        task.status = Task.Status.COMPLETED
        task.save()
        self.assertNotIn(task.title, self.client.get(url, {'dashboard': '1'}).json()['preview'])

    def test_custom_task_types_and_filtering(self):
        url = reverse('tasks:create_type')
        home = reverse('tasks:home')
        self.client.force_login(self.intern)
        self.assertEqual(self.client.post(url, {'name': 'Monitoring'}).status_code, 403)
        self.assertNotContains(self.client.get(home), 'Add type')
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.post(url, {'name': ' Monitoring '}).status_code, 201)
        self.assertNotContains(self.client.get(home), '>Regular</option>')
        self.assertNotContains(self.client.get(home), '>Ad hoc</option>')
        self.assertEqual(self.client.post(url, {'name': 'Regular'}).status_code, 201)
        for name in ('monitoring', 'regular', '   '):
            self.assertEqual(self.client.post(url, {'name': name}).status_code, 400)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('tasks:assign')), 'Monitoring')
        data = {**self.assignment(self.intern), 'kind': 'Monitoring'}
        self.assertRedirects(self.client.post(reverse('tasks:assign'), data), home)
        task = Task.objects.get()
        self.assertContains(self.client.get(reverse('tasks:edit', args=[task.pk])), 'value="Monitoring" selected')
        self.client.force_login(self.intern)
        page = self.client.get(home, {'kind': 'Monitoring'})
        self.assertEqual(list(page.context['page']), [task])
        self.assertNotContains(page, 'Apply filters')
        self.assertContains(self.client.get(home, {'kind': 'Regular'}), 'No tasks match these filters.')

    def test_manage_task_types(self):
        edit, delete = reverse('tasks:edit_type'), reverse('tasks:delete_type')
        self.client.force_login(self.admin)
        self.client.post(reverse('tasks:create_type'), {'name': 'Checks'})
        task = Task.objects.create(title='Monitor', kind='Checks', intern=self.intern, work_date=timezone.localdate())
        self.assertContains(self.client.get(reverse('tasks:home')), 'View types')
        self.assertEqual(self.client.post(edit, {'original': 'Checks', 'name': 'Monitoring'}).status_code, 200)
        task.refresh_from_db()
        self.assertEqual(task.kind, 'Monitoring')
        data = {'original': 'Monitoring'}
        self.assertEqual(self.client.post(delete, data).status_code, 409)
        task.kind = ''
        task.save()
        self.client.force_login(self.intern)
        self.assertEqual(self.client.post(delete, data).status_code, 403)
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.post(delete, data).status_code, 200)
        self.assertNotIn('Monitoring', dict(Task.kind_choices()))

    def test_comments_and_replies_stay_with_the_update(self):
        from .models import TaskActivity
        task = Task.objects.create(intern=self.intern, title='Monitor', work_date=timezone.localdate())
        other = Task.objects.create(intern=self.other, title='Private', work_date=timezone.localdate())
        update = task.activity.create(actor=self.intern, kind=TaskActivity.Kind.PROGRESS, remarks='Checked logs')
        reply = reverse('tasks:reply', args=[task.pk, update.pk])
        detail = reverse('tasks:detail', args=[task.pk])
        comment = reverse('tasks:comment', args=[task.pk])
        self.client.force_login(self.mentor)
        self.assertContains(self.client.get(detail), 'Post reply')
        self.assertContains(self.client.post(reply, {'remarks': ' '}), 'This field is required')
        self.assertEqual(self.client.post(reply, {'remarks': 'Thanks'}).status_code, 302)
        self.assertEqual(update.replies.get().remarks, 'Thanks')
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(reverse('tasks:reply', args=[other.pk, update.pk]), {'remarks':'No'}).status_code, 404)
        self.assertEqual(self.client.post(comment, {'remarks': 'Follow up'}).status_code, 302)
        self.client.force_login(self.intern)
        self.assertEqual(self.client.post(reply, {'remarks': 'Denied'}).status_code, 403)
        page = self.client.get(detail)
        self.assertContains(page, 'Thanks', count=1)
        self.assertContains(page, 'Follow up')
        self.assertNotContains(page, 'Post reply')

    def test_edit_assigned_interns(self):
        self.client.force_login(self.admin)
        data = self.assignment(self.intern)
        self.client.post(reverse('tasks:assign'), data)
        original = Task.objects.get()
        edit = reverse('tasks:edit', args=[original.pk])
        both = {**data, 'interns': [self.intern.pk, self.other.pk]}
        self.assertEqual(self.client.get(edit).context['form'].initial['interns'], [self.intern.pk])
        self.assertEqual(self.client.post(edit, both).status_code, 302)
        second = Task.objects.get(intern=self.other)
        self.assertEqual(second.assignment_group, original.assignment_group)
        self.assertContains(self.client.get(reverse('tasks:home')), '+1 more')
        self.assertContains(self.client.get(reverse('tasks:detail', args=[second.pk])), self.intern.username)
        self.assertEqual(self.client.post(edit, {'interns': [], 'title': 'test'}).status_code, 200)
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.post(edit, both).status_code, 200)
        self.assertNotContains(self.client.get(edit), self.other.username)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(edit, self.assignment(self.other)), reverse('tasks:detail', args=[second.pk]))
        self.client.force_login(self.intern)
        self.assertEqual(self.client.get(reverse('tasks:detail', args=[original.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('tasks:update_status', args=[original.pk]), {'status':'completed'}).status_code, 404)

    def test_grouped_task_edit_and_delete(self):
        self.client.force_login(self.admin)
        data = self.assignment(self.intern)
        self.client.post(reverse('tasks:assign'), data)
        task = Task.objects.get()
        edit = reverse('tasks:edit', args=[task.pk])
        delete = reverse('tasks:delete', args=[task.pk])
        self.assertContains(self.client.get(edit), "Delete task")
        data['interns'].append(self.other.pk)
        task.status = Task.Status.IN_PROGRESS
        task.save()
        for _ in range(2):
            self.assertEqual(self.client.post(edit, data).status_code, 302)
        home = reverse('tasks:home')
        listing = self.client.get(home)
        self.assertEqual(listing.context['page'].paginator.count, 1)
        self.assertEqual(dict(listing.context['totals'])['In Progress'], 1)
        self.assertEqual(dict(listing.context['totals'])['Pending'], 0)
        self.assertContains(listing, '<strong>Review logs</strong>', count=1)
        self.assertEqual(self.client.get(home, {'status':'in_progress'}).context['page'].paginator.count, 1)
        self.assertEqual(self.client.get(delete).status_code, 405)
        self.client.post(delete)
        self.assertEqual(Task.objects.filter(assigned=True).count(), 2)
        for user in (self.intern, self.mentor):
            self.client.force_login(user)
            self.assertEqual(self.client.post(delete, {'confirm':task.pk}).status_code, 403)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(delete, {'confirm':task.pk}), home)
        self.assertFalse(Task.objects.filter(assigned=True).exists())
