from datetime import date, time, timedelta

from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.roles import ADMIN, INTERN, MENTOR

from .models import Availability, AvailabilityRequest, Rotation, RotationAssignment, RotationDay, RotationHoliday, ScheduleGroup
from .selectors import schedule_rows


class ScheduleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def account(name, role, mentor=None):
            user = User.objects.create_user(name, email=f'{name}@example.test', mentor=mentor)
            user.groups.add(Group.objects.get_or_create(name=role)[0])
            return user

        cls.admin = account('schedule-admin', ADMIN)
        cls.mentor = account('schedule-mentor', MENTOR)
        cls.intern = account('assigned-intern', INTERN, cls.mentor)
        cls.other = account('other-intern', INTERN)
        today = timezone.localdate()
        cls.monday = today - timedelta(days=today.weekday())
        cls.work_date = cls.monday + timedelta(days=7)
        cls.rotation = Rotation.objects.create(name='Two-week rotation', starts_on=cls.monday, weeks=2)
        RotationDay.objects.create(rotation=cls.rotation, week=2, weekday=0, availability=Availability.FULL,
                                   starts_at=time(8), split_at=time(12), ends_at=time(17))
        RotationAssignment.objects.create(intern=cls.intern, rotation=cls.rotation, effective_on=cls.monday)

    def setUp(self):
        self.home = reverse('scheduling:home')
        self.requests = self.home + '?tab=requests'
        self.configure = reverse('scheduling:configure')

    def cell(self, intern=None, selected=None):
        return schedule_rows([intern or self.intern], [selected or self.work_date])[0][1][0]

    def test_daily_and_monthly_use_same_schedule_without_private_reasons(self):
        holiday = self.work_date + timedelta(days=1)
        RotationHoliday.objects.create(rotation=self.rotation, date=holiday)
        self.client.force_login(self.intern)
        daily = self.client.get(self.home, {'date': self.work_date})
        self.assertContains(daily, '08:00–17:00')
        self.assertContains(daily, 'Full-Day Schedule')
        self.assertContains(daily, 'aria-label="Monthly intern calendar"')
        self.assertContains(daily, 'aria-current="date">', count=1)
        self.assertEqual(daily.context['dates'][self.work_date.day - 1], self.work_date)
        self.assertNotContains(daily, '>Schedule Matrix</a>')
        matrix = self.client.get(self.home, {'tab': 'matrix', 'month': self.work_date.strftime('%Y-%m')})
        self.assertContains(matrix, 'schedule-full')
        if holiday.month == self.work_date.month:
            self.assertContains(matrix, 'schedule-holiday')
        self.assertNotContains(matrix, self.other.username)
        self.assertEqual(self.cell(selected=self.work_date + timedelta(days=2)).label, 'Unconfigured')
        february = self.client.get(self.home, {'tab': 'matrix', 'month': '2028-02'})
        self.assertEqual(len(february.context['dates']), 29)
        self.assertEqual(february.context['previous'].month, 1)
        self.assertEqual(february.context['next'], date(2028, 3, 1))

    def test_team_week_crosses_months_and_personal_calendar_respects_scope(self):
        self.client.force_login(self.mentor)
        response = self.client.get(self.home, {'date': '2026-12-31'})
        self.assertContains(response, 'Weekly schedule matrix')
        self.assertEqual(response.context['dates'], [date(2026, 12, 28) + timedelta(days=i) for i in range(7)])
        self.assertEqual(response.context['next_week'], date(2027, 1, 7))
        self.assertContains(response, f'?intern={self.intern.pk}&amp;date=2026-12-31')
        personal = self.client.get(self.home, {'intern': self.intern.pk, 'date': '2026-12-31'})
        self.assertContains(personal, 'Monthly intern calendar')
        self.assertEqual(len(personal.context['dates']), 31)
        self.assertTrue(all(len(week) == 7 for week in personal.context['month_weeks']))
        self.assertEqual(self.client.get(self.home, {'intern': self.other.pk}).status_code, 404)

    def test_only_approved_requests_change_availability_and_mentor_scope_is_enforced(self):
        self.client.force_login(self.intern)
        request_url = reverse('scheduling:file_request')
        payload = {'date': self.work_date.isoformat(), 'kind': 'morning', 'reason': 'Appointment'}
        self.assertRedirects(self.client.post(request_url, payload), self.requests)
        item = AvailabilityRequest.objects.get()
        self.assertEqual(self.cell().label, 'Scheduled')
        self.assertEqual(self.client.post(request_url, payload).status_code, 200)
        self.assertEqual(AvailabilityRequest.objects.count(), 1)
        self.assertEqual(self.client.post(self.requests, {'action': 'decide', 'pk': item.pk, 'status': 'approved'}).status_code, 403)

        self.client.force_login(self.mentor)
        unrelated = AvailabilityRequest.objects.create(intern=self.other, date=self.work_date, kind='absence', reason='Private request')
        self.assertNotContains(self.client.get(self.requests), 'Private request')
        self.assertEqual(self.client.post(self.requests, {
            'action': 'decide', 'pk': unrelated.pk, 'status': 'approved',
        }).status_code, 404)
        self.assertRedirects(self.client.post(self.requests, {
            'action': 'decide', 'pk': item.pk, 'status': 'approved', 'remarks': 'Approved',
        }), self.requests)
        self.assertEqual(self.cell().label, 'Half-day (morning shift)')
        self.assertEqual(self.cell().hours, '08:00–12:00')
        self.assertEqual(self.cell().original_label, 'Scheduled')

    def configuration(self, intern, start, name='Replacement'):
        return {
            'name': name, 'starts_on': start.isoformat(), 'weeks': 1, 'interns': str(intern.pk),
            'days-TOTAL_FORMS': '1', 'days-INITIAL_FORMS': '1',
            'days-0-week': '1', 'days-0-weekday': '0', 'days-0-availability': 'afternoon',
        }

    def confirm(self, url, data):
        response = self.client.post(url, {**data, 'intent': 'preview'})
        self.assertContains(response, 'Generated pattern preview')
        return self.client.post(url, {**data, 'intent': 'save', 'confirmation': response.context['confirmation']})

    def test_preview_group_assignment_overlap_and_version_history(self):
        self.client.force_login(self.admin)
        data = self.configuration(self.intern, self.work_date)
        blocked = self.confirm(self.configure, data)
        self.assertContains(blocked, 'already has a rotation')
        self.assertFalse(Rotation.objects.filter(name='Replacement').exists())
        edit = reverse('scheduling:edit_rotation', args=[self.rotation.pk])
        future = self.work_date + timedelta(days=7)
        version = self.confirm(edit, self.configuration(self.intern, future))
        self.assertEqual(version.status_code, 302)
        self.assertEqual(self.cell(selected=self.work_date).label, 'Scheduled')
        self.assertEqual(self.cell(selected=future).label, 'Half-day (afternoon shift)')
        group = ScheduleGroup.objects.create(name='Group B')
        group.interns.add(self.other)
        group_data = self.configuration(self.other, future, name='Group rotation')
        group_data.pop('interns')
        result = self.confirm(self.configure, {**group_data, 'group': group.pk})
        self.assertEqual(result.status_code, 302)
        self.assertEqual(self.cell(self.other, future).group, group.name)

    def test_adjustment_affects_only_selected_date_and_records_reason(self):
        url = reverse('scheduling:cell', args=[self.intern.pk, self.work_date.isoformat()])
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.post(url, {'availability': 'off', 'reason': 'Team event'}).status_code, 403)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(url, {'availability': 'off', 'reason': 'Team event'}), url)
        self.assertEqual(self.cell().label, 'Not scheduled')
        self.assertEqual(self.cell().original_label, 'Scheduled')
        self.assertEqual(self.cell(selected=self.work_date + timedelta(days=14)).label, 'Scheduled')

    def test_rest_days_do_not_require_daily_reports(self):
        today = timezone.localdate()
        from .models import ScheduleOverride
        ScheduleOverride.objects.create(intern=self.intern, date=today, availability=Availability.OFF)
        self.client.force_login(self.intern)
        url = reverse('reporting:daily')
        self.assertContains(self.client.get(url), 'No daily report is expected today.')
        self.client.post(url, {'notes': 'Unexpected submission'})
        self.assertFalse(self.intern.daily_reports.exists())
