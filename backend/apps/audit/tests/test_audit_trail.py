from io import BytesIO
from xml.etree import ElementTree as XML
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from ..models import AuditEvent


class AuditTrailTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.admin = users.objects.create_superuser(username='admin', email='admin@example.test')
        cls.intern = users.objects.create_user(
            username='intern', email='intern@example.test', first_name='Test', last_name='Intern',
            password='test-password-only-for-audit-tests',
        )
        cls.intern_group = Group.objects.get_or_create(name='Intern')[0]
        cls.intern.groups.add(cls.intern_group)

    def test_account_changes_are_visible_and_read_only_for_admin(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('accounts:edit_user', args=(self.intern.pk,)), {
            'username': self.intern.username, 'email': 'updated@example.test',
            'first_name': self.intern.first_name, 'last_name': self.intern.last_name,
            'groups': [self.intern_group.pk],
        })
        self.assertEqual(response.status_code, 302)
        event = AuditEvent.objects.get(action=AuditEvent.Action.DEACTIVATE)
        self.assertEqual(event.actor_id, self.admin.pk)
        self.assertEqual(event.actor_role, AuditEvent.Role.ADMIN)
        self.assertEqual(event.previous_values, {'is_active': True})
        self.assertEqual(event.new_values, {'is_active': False, 'email': 'Changed (value withheld)'})

        url = reverse('audit:detail', args=(event.pk,))
        self.assertContains(self.client.get(url), 'Record changes')
        self.assertEqual(self.client.post(url, {'description': 'modified'}).status_code, 405)
        self.assertContains(self.client.get(reverse('audit:home'), {'actor_role': 'admin'}), 'Deactivated user')
        self.assertNotContains(self.client.get(reverse('audit:home'), {'actor_role': 'intern'}), 'Deactivated user')
        self.assertEqual(self.client.get(reverse('audit:export'), {'module': 'users'}).status_code, 200)
        self.assertTrue(AuditEvent.objects.filter(module=AuditEvent.Module.AUDIT, action=AuditEvent.Action.EXPORT).exists())

    def test_intern_cannot_view_audit_pages_or_export(self):
        event = AuditEvent.objects.create(
            module=AuditEvent.Module.USERS, action=AuditEvent.Action.CREATE,
            actor_identifier='admin', actor_role=AuditEvent.Role.ADMIN, description='Created user',
        )
        self.client.force_login(self.intern)
        for url in (reverse('audit:home'), reverse('audit:export'), reverse('audit:detail', args=(event.pk,))):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_login_failure_never_records_submitted_credentials(self):
        secret = 'arbitrary-text-that-might-be-a-password'
        self.client.post(reverse('accounts:login'), {'username': secret, 'password': secret})
        event = AuditEvent.objects.get(action=AuditEvent.Action.LOGIN_FAILED)
        self.assertEqual(event.outcome, AuditEvent.Outcome.FAILURE)
        self.assertEqual(event.actor_identifier, 'Unknown account')
        self.assertEqual(event.previous_values, {})
        self.assertEqual(event.new_values, {})
        self.assertNotIn(secret, event.description)

    def test_filtered_excel_and_pdf_exports(self):
        self.client.force_login(self.admin)
        AuditEvent.objects.create(
            module=AuditEvent.Module.USERS, action=AuditEvent.Action.CREATE,
            actor_identifier='=example', actor_role=AuditEvent.Role.ADMIN, description='Included audit event',
        )
        AuditEvent.objects.create(
            module=AuditEvent.Module.AUTH, action=AuditEvent.Action.LOGIN,
            actor_identifier='admin', actor_role=AuditEvent.Role.ADMIN, description='Excluded audit event',
        )
        page = self.client.get(reverse('audit:home'), {'module': 'users'})
        self.assertContains(page, 'id="audit-export"')
        self.assertContains(page, 'format=pdf&amp;module=users')
        self.assertNotContains(page, 'Review system activities and record changes.')

        xlsx = self.client.get(reverse('audit:export'), {'module': 'users', 'format': 'xlsx'})
        self.assertEqual(xlsx.status_code, 200)
        with ZipFile(BytesIO(xlsx.content)) as archive:
            worksheet = XML.fromstring(archive.read('xl/worksheets/sheet1.xml'))
            rows = worksheet.findall('.//{*}row')
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1].find('{*}c[@r="C2"]').get('t'), 'inlineStr')
            self.assertIn('Included audit event', list(rows[1].itertext()))
            self.assertNotIn('Excluded audit event', list(worksheet.itertext()))

        pdf = self.client.get(reverse('audit:export'), {'module': 'users', 'format': 'pdf'})
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b'%PDF-'))
        self.assertEqual(pdf.headers['Content-Disposition'], 'attachment; filename="audit-trail.pdf"')
        exports = AuditEvent.objects.filter(action=AuditEvent.Action.EXPORT)
        self.assertCountEqual(list(exports.values_list('new_values', flat=True)), [
            {'format': 'XLSX', 'record_count': 1}, {'format': 'PDF', 'record_count': 1},
        ])
