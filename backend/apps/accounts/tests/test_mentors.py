from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.roles import ADMIN, INTERN, MENTOR


class MentorAssignmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.groups = {role: Group.objects.get_or_create(name=role)[0] for role in (ADMIN, INTERN, MENTOR)}
        cls.admin = cls.create_user('admin', ADMIN)

    @classmethod
    def create_user(cls, username, role):
        user = User.objects.create_user(username=username, email=f'{username}@example.test')
        user.groups.add(cls.groups[role])
        return user

    def test_admin_creates_mentor_and_assigns_intern(self):
        self.client.force_login(self.admin)
        create = reverse('accounts:create_user')
        response = self.client.post(create, {
            'username': 'mentor', 'email': 'mentor@example.test', 'first_name': 'Test', 'last_name': 'Mentor',
            'password1': 'Long-test-passphrase-022', 'password2': 'Long-test-passphrase-022',
            'groups': [self.groups[MENTOR].pk],
        })
        self.assertRedirects(response, reverse('accounts:home'))
        mentor = User.objects.get(username='mentor')
        self.assertEqual(list(mentor.groups.values_list('name', flat=True)), [MENTOR])
        intern = self.create_user('assigned-intern', INTERN)
        self.create_user('other-intern', INTERN)
        edit = reverse('accounts:edit_user', args=[intern.pk])
        self.assertRedirects(self.client.post(edit, {
            'username': intern.username, 'email': intern.email, 'mentor': mentor.pk,
            'groups': [self.groups[INTERN].pk], 'is_active': 'on',
        }), reverse('accounts:home'))
        intern.refresh_from_db()
        self.assertEqual(intern.mentor, mentor)

        self.client.force_login(mentor)
        dashboard = self.client.get(reverse('dashboard'))
        self.assertContains(dashboard, intern.username)
        self.assertNotContains(dashboard, 'other-intern')
        self.assertEqual(self.client.get(edit).status_code, 403)

    def test_admin_cannot_assign_an_intern_as_a_mentor(self):
        self.client.force_login(self.admin)
        intern = self.create_user('intern', INTERN)
        other = self.create_user('another-intern', INTERN)
        response = self.client.post(reverse('accounts:edit_user', args=[intern.pk]), {
            'username': intern.username, 'email': intern.email, 'mentor': other.pk,
            'groups': [self.groups[INTERN].pk], 'is_active': 'on',
        })
        self.assertFormError(response.context['form'], 'mentor', 'Select a valid choice. That choice is not one of the available choices.')
        intern.refresh_from_db()
        self.assertIsNone(intern.mentor_id)
