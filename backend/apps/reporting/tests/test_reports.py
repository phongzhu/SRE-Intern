from datetime import timedelta
from importlib import import_module
from io import BytesIO
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from django.apps import apps
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.notifications.models import NotificationRecipient
from apps.reporting.models import DailyReport, Report, ReportFile, WeeklyReport
from apps.scheduling.models import Availability, ScheduleOverride


class ReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def account(name, role, **values):
            user = User.objects.create_user(name, email=f'{name}@example.test', **values)
            user.groups.add(Group.objects.get_or_create(name=role)[0])
            return user

        cls.admin = account('admin', 'Admin')
        cls.mentor = account('mentor', 'Mentor')
        cls.stranger = account('stranger', 'Mentor')
        cls.intern = account('intern', 'Intern', mentor=cls.mentor)
        cls.other = account('other', 'Intern')
        cls.today = timezone.localdate()
        cls.week = cls.today - timedelta(days=cls.today.weekday())

    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)

    def weekly(self, **values):
        return {'type': 'weekly', 'intent': 'submit', 'number': 3, 'start': self.week, 'end': self.week + timedelta(days=4),
                'experience': 'Learned alerting', 'activities': 'Built a dashboard', **values}

    def daily(self, **values):
        return {'type': 'daily', 'intent': 'submit', 'number': 12, 'start': self.today, 'shift': '8 AM – 5 PM', 'hours': '7.5',
                'activities': 'Checked kiosks', **values}

    def save(self, data, user=None, status=200):
        self.client.force_login(user or self.intern)
        response = self.client.post(reverse('reporting:save'), data)
        self.assertEqual(response.status_code, status, response.content[:300])
        return response.json() if status in (200, 400, 409) else None

    def review(self, report, user, action, feedback='', version=None, status=200):
        self.client.force_login(user)
        response = self.client.post(reverse('reporting:review', args=[report['id']]), {
            'action': action, 'feedback': feedback, 'version': version or report['version'],
        })
        self.assertEqual(response.status_code, status, response.content[:300])
        return response.json().get('report') if status == 200 else response

    def rows(self, user):
        self.client.force_login(user)
        return [row['id'] for row in self.client.get(reverse('reporting:data')).json()['rows']]

    def test_draft_is_private_until_submitted(self):
        draft = self.save(self.weekly(intent='draft', experience='', number=''))['report']
        self.assertEqual(draft['status'], 'Draft')
        detail = reverse('reporting:detail', args=[draft['id']])
        for user in (self.admin, self.mentor, self.other):
            self.assertEqual(self.rows(user), [])
            self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertFalse(NotificationRecipient.objects.exists())
        sent = self.save(self.weekly(id=draft['id'], version=draft['version']))['report']
        self.assertEqual((sent['id'], sent['status']), (draft['id'], 'Submitted'))
        for user in (self.admin, self.mentor, self.intern):
            self.assertEqual(self.rows(user), [draft['id']])
        for user in (self.stranger, self.other):
            self.assertEqual(self.rows(user), [])
            self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(
            set(NotificationRecipient.objects.values_list('user__username', flat=True)), {'admin', 'mentor'},
        )
        self.assertTrue(AuditEvent.objects.filter(module='reports', action='submit', actor=self.intern).exists())

    def test_revision_keeps_the_reviewed_version_until_resubmitted(self):
        report = self.save(self.weekly())['report']
        self.review(report, self.mentor, 'revise', status=409)
        returned = self.review(report, self.mentor, 'revise', 'Add dates')
        self.assertEqual(returned['status'], 'Needs Revision')
        self.review(returned, self.mentor, 'approve', status=409)
        draft = self.save(self.weekly(intent='draft', activities='Unfinished edit', id=report['id'], version=returned['version']))['report']
        self.assertEqual(draft['revision']['activities'], 'Unfinished edit')
        self.assertEqual(draft['activities'], 'Built a dashboard')
        self.client.force_login(self.mentor)
        seen = self.client.get(reverse('reporting:detail', args=[report['id']]))
        self.assertNotContains(seen, 'Unfinished edit')
        final = self.save(self.weekly(activities='Dated work', id=report['id'], version=draft['version']))['report']
        self.assertNotIn('revision', final)
        approved = self.review(final, self.admin, 'approve')
        self.assertEqual([item['status'] for item in approved['history']],
                         ['Submitted', 'Needs Revision', 'Resubmitted', 'Approved'])
        self.assertEqual(approved['history'][0]['snapshot']['activities'], 'Built a dashboard')
        self.save(self.weekly(id=report['id'], version=approved['version']), status=403)
        self.client.force_login(self.intern)
        feedback = self.client.get(reverse('reporting:data')).json()['feedback']
        self.assertEqual([item['feedback'] for item in feedback], ['Add dates'])

    def test_stale_changes_are_refused(self):
        draft = self.save(self.weekly(intent='draft'))['report']
        self.save(self.weekly(intent='draft', id=draft['id'], version=draft['version']))
        self.save(self.weekly(id=draft['id'], version=draft['version']), status=409)
        report = Report.objects.get()
        sent = self.save(self.weekly(id=draft['id'], version=report.version))['report']
        self.review(sent, self.mentor, 'start')
        self.review(sent, self.admin, 'approve', status=409)

    def test_only_reviewers_review_and_only_authors_edit(self):
        report = self.save(self.weekly())['report']
        self.review(report, self.intern, 'approve', status=403)
        self.review(report, self.stranger, 'approve', status=404)
        self.save(self.weekly(id=report['id'], version=report['version']), user=self.other, status=404)
        self.save(self.weekly(), user=self.mentor, status=403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('reporting:data')).status_code, 302)

    def test_validation_and_one_report_per_period(self):
        self.save(self.weekly(experience=''), status=400)
        self.save(self.weekly(end=self.week + timedelta(days=7)), status=400)
        self.save(self.daily(start=self.today + timedelta(days=1)), status=400)
        self.save(self.daily(hours=25), status=400)
        self.save({**self.daily(), 'type': 'other'}, status=400)
        self.assertFalse(Report.objects.exists())
        self.save(self.weekly())
        self.save(self.weekly(start=self.week + timedelta(days=1)), status=409)
        self.save(self.daily())
        self.save(self.daily(intent='draft'), status=409)
        self.assertEqual(Report.objects.count(), 2)
        self.save(self.weekly(), user=self.other)

    def test_daily_reports_take_feedback_without_approval(self):
        report = self.save(self.daily())['report']
        self.assertEqual(report['hours'], 7.5)
        self.assertFalse(NotificationRecipient.objects.exists())
        self.review(report, self.mentor, 'approve', status=409)
        reviewed = self.review(report, self.mentor, 'feedback', 'Good detail')
        self.assertEqual(reviewed['status'], 'Submitted')
        self.assertEqual(NotificationRecipient.objects.get().user, self.intern)

    def test_days_off_do_not_expect_a_daily_report(self):
        ScheduleOverride.objects.create(intern=self.intern, date=self.today, availability=Availability.OFF)
        self.client.force_login(self.intern)
        self.assertTrue(self.client.get(reverse('reporting:data')).json()['dayOff'])
        self.assertIn('No daily report is expected', self.save(self.daily(), status=409)['error'])
        self.assertFalse(Report.objects.exists())

    def test_attachments_follow_report_access(self):
        technical = {'type': 'technical', 'upload': 'true', 'title': 'Findings', 'category': 'Research Report',
                     'start': self.today, 'end': self.today, 'description': 'Summary'}
        self.save({**technical, 'intent': 'submit'}, status=400)
        self.save({**technical, 'intent': 'submit', 'keep': '99'}, status=400)
        self.save({**technical, 'attachment': SimpleUploadedFile('page.html', b'x')}, status=400)
        self.save({**technical, 'attachment': SimpleUploadedFile('big.pdf', b'x' * (9 * 1024 * 1024 + 1))}, status=400)
        draft = self.save({**technical, 'intent': 'draft', 'attachment': SimpleUploadedFile('first.pdf', b'first')})['report']
        first = ReportFile.objects.get()
        with self.captureOnCommitCallbacks(execute=True):
            sent = self.save({**technical, 'intent': 'submit', 'id': draft['id'], 'version': draft['version'],
                              'attachment': SimpleUploadedFile('final.pdf', b'final')})['report']
        self.assertEqual([item['name'] for item in sent['files']], ['final.pdf'])
        self.assertFalse(first.file.storage.exists(first.file.name))
        url = reverse('reporting:file', args=[sent['files'][0]['id']])
        for user, status in ((self.intern, 200), (self.mentor, 200), (self.admin, 200), (self.other, 404), (self.stranger, 404)):
            self.client.force_login(user)
            self.assertEqual(self.client.get(url).status_code, status)
        returned = self.review(sent, self.mentor, 'revise', 'Replace the file')
        revised = self.save({**technical, 'intent': 'draft', 'id': sent['id'], 'version': returned['version'],
                             'attachment': SimpleUploadedFile('private.pdf', b'private')})['report']
        private = reverse('reporting:file', args=[revised['revision']['files'][0]['id']])
        self.assertEqual(self.client.get(private).status_code, 200)
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.get(private).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_exports_contain_only_visible_reports(self):
        self.save(self.weekly(activities='=1+1 <visible>'))
        self.save(self.weekly(activities='Unassigned work'), user=self.other)
        url = reverse('reporting:export')

        def sheet(user, **query):
            self.client.force_login(user)
            response = self.client.get(url, {'report': 'weekly', 'format': 'xlsx', **query})
            return ZipFile(BytesIO(response.content)).read('xl/worksheets/sheet1.xml').decode()

        self.assertIn('=1+1 &lt;visible&gt;', sheet(self.mentor))
        self.assertNotIn('Unassigned work', sheet(self.mentor))
        self.assertIn('Unassigned work', sheet(self.admin))
        self.assertNotIn('Unassigned work', sheet(self.admin, owner=self.intern.pk))
        self.assertNotIn('Unassigned work', sheet(self.admin, status='Approved'))
        for report in ('daily', 'consolidated', 'weekly', 'technical', 'accomplishments', 'submissions'):
            response = self.client.get(url, {'report': report, 'format': 'pdf'})
            self.assertTrue(response.content.startswith(b'%PDF-'), report)

    def test_weekly_reminder_skips_submitted_reports(self):
        self.save(self.weekly())
        self.save(self.weekly(intent='draft'), user=self.other)
        NotificationRecipient.objects.all().delete()
        call_command('remind_weekly_reports', verbosity=0)
        self.assertEqual(NotificationRecipient.objects.get().user, self.other)

    def test_earlier_links_open_the_matching_section(self):
        self.client.force_login(self.intern)
        for name, args, section in (('daily', [], 'daily'), ('weekly_create', [], 'new/weekly'), ('weekly_detail', [7], 'weekly')):
            response = self.client.get(reverse(f'reporting:{name}', args=args))
            self.assertEqual(response['Location'], f"{reverse('reporting:home')}#{section}")

    def test_earlier_reports_are_copied(self):
        now = timezone.now()
        old = WeeklyReport.objects.create(
            intern=self.intern, week_start=self.week, week_end=self.week + timedelta(days=4), tasks_accomplished='New text',
            technical_findings='Finding', skills_gained='Skill', next_steps='Next', status='approved', revision_number=2,
            submitted_at=now - timedelta(hours=1),
        )
        old.revisions.create(revision_number=1, status='revision', submitted_at=now - timedelta(hours=3), snapshot={
            'week_start': str(self.week), 'week_end': str(self.week), 'tasks_accomplished': 'Old text'})
        old.review_events.create(reviewer=self.admin, action='approved', feedback='Well done')
        for kind, issues in (('sod', ''), ('eod', 'Slow VPN')):
            DailyReport.objects.create(intern=self.intern, date=self.today, kind=kind, availability='Scheduled', issues=issues, task_snapshot=[
                {'id': 1, 'title': 'Check logs', 'status_label': 'Completed', 'updates': [{'remarks': 'All clear', 'issues': ''}]}])
        import_module('apps.reporting.migrations.0005_copy_earlier_reports').copy_reports(apps, None)

        weekly = Report.objects.get(kind='weekly')
        self.assertEqual((weekly.status, weekly.content['activities'], weekly.content['experience']),
                         ('approved', 'New text', 'Finding\n\nSkill'))
        self.assertEqual([event.label for event in weekly.events.all()], ['Submitted', 'Resubmitted', 'Approved'])
        self.assertEqual(weekly.events.first().snapshot['activities'], 'Old text')
        daily = Report.objects.get(kind='daily')
        self.assertIn('End of day\n- Check logs (Completed)\n  All clear', daily.content['activities'])
        self.assertEqual(daily.content['problems'], 'Slow VPN')
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.get(reverse('reporting:detail', args=[weekly.pk])).status_code, 200)
        self.assertEqual(len(self.rows(self.admin)), 2)
