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

    def test_intern_team_schedule_is_read_only(self):
        self.client.force_login(self.other)
        AvailabilityRequest.objects.create(intern=self.intern, date=self.work_date, kind='absence', reason='Private request')
        response = self.client.get(self.home, {'tab': 'team', 'date': self.work_date})
        self.assertContains(response, 'aria-label="Weekly schedule matrix"')
        self.assertContains(response, self.intern.username)
        self.assertContains(response, '08:00–17:00')
        self.assertContains(response, 'name="tab" value="team"')
        self.assertContains(response, 'tab=team&amp;date=')
        self.assertNotContains(response, 'Private request')
        self.assertContains(response, 'schedule-intern-link')
        self.assertContains(response, f'tab=team&amp;intern={self.intern.pk}')
        monthly = self.client.get(self.home, {'tab': 'team', 'intern': self.intern.pk, 'date': self.work_date})
        self.assertContains(monthly, 'Monthly intern calendar')
        self.assertEqual(monthly.context['person'], self.intern)
        self.assertContains(monthly, '08:00–17:00')
        self.assertContains(monthly, 'Team schedule</a>')
        self.assertNotContains(monthly, 'Private request')
        self.assertNotContains(monthly, reverse('scheduling:cell', args=[self.intern.pk, self.work_date]))
        self.assertEqual(self.client.get(self.home, {'tab': 'team', 'intern': self.admin.pk}).status_code, 404)
        self.assertEqual([row[0] for row in response.context['rows']], [self.intern])
        cell = reverse('scheduling:cell', args=[self.intern.pk, self.work_date])
        self.assertNotContains(response, cell)
        self.assertEqual(self.client.get(cell).status_code, 404)
        self.assertEqual(self.client.post(self.home + '?tab=team').status_code, 403)
        self.assertNotContains(self.client.get(self.requests), 'Private request')
        self.assertNotContains(self.client.get(self.home, {'tab': 'team', 'q': 'missing'}), self.intern.username)

    def test_request_history_is_separate_and_scoped(self):
        AvailabilityRequest.objects.create(intern=self.intern, date=self.work_date, kind='absence', reason='Still pending')
        for intern, reason in [(self.intern, 'My previous request'), (self.other, 'Other previous request')]:
            AvailabilityRequest.objects.create(intern=intern, date=self.monday, kind='absence', reason=reason,
                                               status=AvailabilityRequest.Status.CANCELLED)
        for user in (self.intern, self.mentor, self.admin):
            self.client.force_login(user)
            pending = self.client.get(self.requests)
            self.assertContains(pending, 'Still pending')
            self.assertNotContains(pending, 'My previous request')
            history = self.client.get(self.home, {'tab': 'history'})
            self.assertContains(history, 'My previous request')
            self.assertNotContains(history, 'Still pending')
            if user != self.admin:
                self.assertNotContains(history, 'Other previous request')
            else:
                self.assertContains(history, 'Other previous request')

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

    def test_admin_deletes_only_confirmed_rotation(self):
        self.rotation.archived_on = timezone.localdate()
        self.rotation.save(update_fields=['archived_on'])
        revision = Rotation.objects.create(name='Later', starts_on=self.work_date, previous_version=self.rotation)
        pk = self.rotation.pk
        url = reverse('scheduling:delete_rotation', args=[pk])
        self.client.force_login(self.intern)
        self.assertEqual(self.client.post(url, {'confirm': pk}).status_code, 403)
        self.client.force_login(self.admin)
        listing = self.client.get(self.home + '?tab=rotations')
        self.assertNotContains(listing, '>View</a>')
        self.assertContains(listing, url)
        self.assertContains(self.client.get(reverse('scheduling:edit_rotation', args=[pk])), url)
        self.assertContains(listing, f'aria-controls="delete-rotation-{pk}"')
        self.assertContains(listing, f'<dialog id="delete-rotation-{pk}"')
        self.assertContains(listing, f'action="{url}"')
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url, {})
        self.assertTrue(Rotation.objects.filter(pk=pk).exists())
        self.assertRedirects(self.client.post(url, {'confirm': pk}), self.home + '?tab=rotations')
        self.assertFalse(Rotation.objects.filter(pk=pk).exists())
        self.assertFalse(RotationAssignment.objects.filter(rotation_id=pk).exists())
        revision.refresh_from_db()
        self.assertIsNone(revision.previous_version_id)
        self.assertTrue(User.objects.filter(pk=self.intern.pk).exists())

    def test_remove_repetition_preserves_current_cycle(self):
        url = reverse('scheduling:stop_repetition', args=[self.rotation.pk])
        last = self.monday + timedelta(days=13)
        self.client.force_login(self.intern)
        self.assertEqual(self.client.post(url, {'last_day': last.isoformat()}).status_code, 403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.home + '?tab=rotations'), 'Remove repetition')
        self.client.post(url, {'last_day': self.monday.isoformat()})
        self.rotation.refresh_from_db()
        self.assertIsNone(self.rotation.ends_on)
        response = self.client.post(url, {'last_day': last.isoformat()}, follow=True)
        self.assertNotContains(response, 'id="stop-repetition"')
        self.rotation.refresh_from_db()
        self.assertEqual(self.rotation.ends_on, last)
        self.assertEqual(self.cell().hours, '08:00–17:00')
        self.assertEqual(self.cell(selected=self.work_date + timedelta(weeks=2)).label, 'Unconfigured')

    def test_group_checkboxes_save_members(self):
        self.client.force_login(self.admin)
        url = reverse('scheduling:create_group')
        self.assertContains(self.client.get(self.home + '?tab=rotations'), url, count=1)
        self.assertContains(self.client.get(url), 'type="checkbox" name="interns"')
        self.assertEqual(self.client.post(url, {'name': 'New team', 'interns': [self.intern.pk, self.other.pk]}).status_code, 302)
        self.assertEqual(ScheduleGroup.objects.get(name='New team').interns.count(), 2)

    def test_single_week_stops_after_sunday(self):
        self.client.force_login(self.admin)
        data = self.configuration(self.other, self.work_date)
        data.pop('weeks')
        data['repetition'] = 'once'
        response = self.confirm(self.configure, data)
        self.assertEqual(response.status_code, 302)
        rotation = Rotation.objects.get(name=data['name'])
        self.assertEqual(rotation.ends_on, self.work_date + timedelta(days=6))
        self.assertEqual(self.cell(self.other, self.work_date + timedelta(days=7)).label, 'Unconfigured')

    def test_two_week_pattern_repeats(self):
        self.client.force_login(self.admin)
        data = self.configuration(self.other, self.work_date)
        data.pop('weeks')
        data.update({'repetition': '2', 'days-TOTAL_FORMS': '2', 'days-INITIAL_FORMS': '2',
                     'days-1-week': '2', 'days-1-weekday': '0', 'days-1-availability': 'morning',
                     'days-1-starts_at': '06:00', 'days-1-ends_at': '14:00'})
        self.assertEqual(self.confirm(self.configure, data).status_code, 302)
        self.assertEqual(Rotation.objects.get(name=data['name']).weeks, 2)
        for week in (1, 3):
            self.assertEqual(self.cell(self.other, self.work_date + timedelta(weeks=week)).hours, '06:00–14:00')

    def test_excluded_date_pickers_round_trip(self):
        self.client.force_login(self.admin)
        data = self.configuration(self.other, self.work_date)
        dates = [self.work_date + timedelta(days=n) for n in (1, 2)]
        values = [day.isoformat() for day in dates]
        preview = self.client.post(self.configure, {
            **data, 'intent': 'preview', 'exclusions': [*values, ''],
        })
        self.assertContains(preview, 'type="date" name="exclusions"', count=2)
        for value in values:
            self.assertContains(preview, f'name="exclusions" value="{value}"')
        saved = self.client.post(self.configure, {
            **data, 'intent': 'save', 'confirmation': preview.context['confirmation'], 'exclusions': values,
        })
        self.assertEqual(saved.status_code, 302)
        rotation = Rotation.objects.get(name=data['name'])
        self.assertEqual(list(rotation.holidays.order_by('date').values_list('date', flat=True)), dates)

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
        self.assertTrue(self.client.get(reverse('reporting:data')).json()['dayOff'])
        response = self.client.post(reverse('reporting:save'), {
            'type': 'daily', 'intent': 'submit', 'start': today.isoformat(), 'number': 1, 'shift': '8 AM – 5 PM',
            'hours': 8, 'activities': 'Unexpected submission',
        })
        self.assertContains(response, 'No daily report is expected', status_code=409)
        self.assertFalse(self.intern.reports.exists())

    def test_revise_future_assignment_on_same_monday(self):
        self.client.force_login(self.admin)
        start = self.work_date + timedelta(weeks=1)
        future = Rotation.objects.create(name='Upcoming', starts_on=start, previous_version=self.rotation)
        assignment = RotationAssignment.objects.create(intern=self.intern, rotation=future, effective_on=start)
        edit = reverse('scheduling:edit_rotation', args=[future.pk])
        self.assertEqual(self.client.get(edit).context['form'].initial['starts_on'], start)
        data = self.configuration(self.intern, start)
        self.assertContains(self.confirm(self.configure, data), 'already has an assignment')
        self.assertEqual(self.confirm(edit, data).status_code, 302)
        assignment.refresh_from_db()
        self.assertEqual(assignment.rotation.previous_version, future)
        self.assertEqual(self.cell(selected=self.work_date).hours, '08:00–17:00')
        self.assertEqual(self.cell(selected=start).label, 'Half-day (afternoon shift)')
        self.assertContains(self.confirm(edit, data), 'already has an assignment')

    def test_same_day_revision_still_checks_later_assignments(self):
        self.client.force_login(self.admin)
        future = Rotation.objects.create(name='Upcoming', starts_on=self.work_date)
        assignment = RotationAssignment.objects.create(intern=self.other, rotation=future, effective_on=self.work_date)
        later = self.work_date + timedelta(weeks=1)
        other = Rotation.objects.create(name='Later', starts_on=later)
        RotationAssignment.objects.create(intern=self.other, rotation=other, effective_on=later)
        edit = reverse('scheduling:edit_rotation', args=[future.pk])
        self.assertContains(self.confirm(edit, self.configuration(self.other, self.work_date)), 'already has an assignment')
        assignment.refresh_from_db()
        self.assertEqual(assignment.rotation, future)

    def test_preview_holiday_and_revision_preserve_dates(self):
        self.client.force_login(self.admin)
        start = self.work_date
        end = start + timedelta(days=16)
        data = {**self.configuration(self.other, start), 'ends_on': end.isoformat(),
                'exclusions': [start.isoformat()], 'days-0-starts_at': '13:00', 'days-0-ends_at': '17:00'}
        preview = self.client.post(self.configure, {**data, 'intent': 'preview'})
        self.assertContains(preview, '>Holiday</span>')
        self.assertNotContains(preview, '13:00–17:00')
        saved = self.client.post(self.configure, {
            **data, 'days-0-starts_at': '13:00:00', 'intent': 'save', 'confirmation': preview.context['confirmation'],
        })
        self.assertEqual(saved.status_code, 302)
        self.assertContains(self.client.get(saved.url), 'Assigned interns (1)')
        self.assertEqual(self.cell(self.other, start).label, 'Holiday')
        self.assertEqual(self.cell(self.other, start + timedelta(days=7)).hours, '13:00–17:00')
        rotation = Rotation.objects.get(name=data['name'])
        edit = self.client.get(reverse('scheduling:edit_rotation', args=[rotation.pk]))
        self.assertContains(edit, 'name="exclusions" value="' + start.isoformat() + '"')
        self.assertEqual(edit.context['form'].initial['ends_on'], end)
