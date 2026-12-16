from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.accounts.roles import ADMIN, INTERN, MENTOR


class SandboxNavigationTests(TestCase):
    def test_navigation_and_access_by_role(self):
        sandbox = reverse('sandbox:home')
        for role in (ADMIN, INTERN, MENTOR):
            with self.subTest(role=role):
                user = get_user_model().objects.create_user(
                    username=role.lower(), email=f'{role.lower()}@example.test',
                )
                user.groups.add(Group.objects.get_or_create(name=role)[0])
                self.client.force_login(user)
                dashboard = self.client.get(reverse('dashboard'))
                if role == MENTOR:
                    self.assertNotContains(dashboard, 'aria-label="Sandbox"')
                    shortcut = self.client.get(reverse('dashboard'), {'view': 'sandbox'})
                    self.assertNotContains(shortcut, 'id="learning"')
                    self.assertEqual(self.client.get(sandbox).status_code, 403)
                else:
                    self.assertContains(dashboard, f'href="{sandbox}"')
                    self.assertContains(self.client.get(sandbox), 'id="learning"')
