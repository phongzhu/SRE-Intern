from datetime import timedelta

from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import LoginFailure, User
from apps.accounts.roles import ADMIN, INTERN

PASSWORD = 'Long-test-passphrase-022'


class SuperuserProtectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser('owner', email='owner@example.test', password=PASSWORD)
        cls.admin = User.objects.create_user('admin', email='admin@example.test', password=PASSWORD)
        cls.admin.groups.add(Group.objects.get_or_create(name=ADMIN)[0])
        cls.intern = User.objects.create_user('intern', email='intern@example.test', password=PASSWORD)
        cls.intern.groups.add(Group.objects.get_or_create(name=INTERN)[0])
        cls.edit_superuser = reverse('accounts:edit_user', args=[cls.superuser.pk])

    def test_admin_cannot_open_or_change_a_superuser(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.edit_superuser).status_code, 403)
        response = self.client.post(self.edit_superuser, {'username': 'renamed', 'email': 'new@example.test'})
        self.assertEqual(response.status_code, 403)
        self.superuser.refresh_from_db()
        self.assertEqual(self.superuser.username, 'owner')
        self.assertTrue(self.superuser.is_active)

    def test_accounts_list_offers_edit_only_where_allowed(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse('accounts:home'))
        self.assertNotContains(page, self.edit_superuser)
        self.assertContains(page, reverse('accounts:edit_user', args=[self.intern.pk]))
        self.client.force_login(self.superuser)
        self.assertContains(self.client.get(reverse('accounts:home')), self.edit_superuser)

    def test_superuser_can_still_edit_a_superuser(self):
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(self.edit_superuser).status_code, 200)

    def test_technical_admin_staff_cannot_change_a_superuser_or_grant_access(self):
        self.admin.is_staff = True
        self.admin.save()
        self.admin.user_permissions.set(
            Permission.objects.filter(content_type__app_label='accounts', content_type__model='user'),
        )
        self.client.force_login(self.admin)
        owner = [self.superuser.pk]
        self.assertEqual(self.client.post(
            reverse('admin:accounts_user_change', args=owner), {'username': 'renamed'},
        ).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:auth_user_password_change', args=owner)).status_code, 403)
        self.assertEqual(self.client.post(
            reverse('admin:accounts_user_delete', args=owner), {'post': 'yes'},
        ).status_code, 403)
        self.client.post(reverse('admin:accounts_user_changelist'), {
            'action': 'delete_selected', '_selected_action': owner, 'post': 'yes',
        })
        self.assertTrue(User.objects.filter(pk=self.superuser.pk, username='owner').exists())

        page = self.client.get(reverse('admin:accounts_user_change', args=[self.intern.pk]))
        self.assertEqual(page.status_code, 200)
        fields = page.context['adminform'].form.fields
        self.assertIn('username', fields)
        for name in ('is_staff', 'is_superuser', 'groups', 'user_permissions'):
            self.assertNotIn(name, fields)


class LoginLimitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser('owner', email='owner@example.test', password=PASSWORD)
        cls.other = User.objects.create_user('other', email='other@example.test', password=PASSWORD)

    def sign_in(self, password=PASSWORD, username='owner', address='192.0.2.1', page='accounts:login'):
        return self.client.post(
            reverse(page), {'username': username, 'password': password}, headers={'X-Real-IP': address},
        )

    def fail(self, times, **kwargs):
        for _ in range(times):
            self.assertEqual(self.sign_in('wrong', **kwargs).status_code, 200)

    def test_fifth_failure_blocks_even_the_right_password(self):
        self.fail(5)
        response = self.sign_in()
        self.assertContains(response, 'Too many failed sign-in attempts. Wait 15 minutes', status_code=429)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(self.sign_in(username='OWNER').status_code, 429)

    def test_block_is_limited_to_the_account_and_address(self):
        self.fail(5)
        self.assertEqual(self.sign_in(username='other').status_code, 302)
        self.client.logout()
        self.assertEqual(self.sign_in(address='192.0.2.2').status_code, 302)

    def test_failures_across_addresses_block_the_account(self):
        for number in range(1, 6):
            self.fail(4, address=f'192.0.2.{number}')
        self.assertEqual(self.sign_in(address='192.0.2.99').status_code, 429)

    def test_block_ends_and_retrying_does_not_extend_it(self):
        self.fail(5)
        self.sign_in('wrong')
        self.assertEqual(LoginFailure.objects.count(), 5)
        LoginFailure.objects.update(created_at=timezone.now() - timedelta(minutes=15, seconds=1))
        self.assertEqual(self.sign_in().status_code, 302)

    def test_success_clears_earlier_failures(self):
        self.fail(4)
        self.assertEqual(self.sign_in().status_code, 302)
        self.assertFalse(LoginFailure.objects.exists())

    def test_unknown_accounts_are_limited_and_not_stored_as_typed(self):
        self.fail(5, username='typed-secret')
        self.assertEqual(self.sign_in(username='typed-secret').status_code, 429)
        self.assertNotIn('typed-secret', str(list(LoginFailure.objects.values())))

    def test_technical_admin_sign_in_shares_the_limit(self):
        self.fail(5, page='admin:login')
        self.assertContains(self.sign_in(page='admin:login'), 'Too many failed sign-in attempts')
        self.assertEqual(self.sign_in().status_code, 429)
