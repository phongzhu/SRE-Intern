from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse

class PortalAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.intern = get_user_model().objects.create_user(
            username='intern', email='intern@example.test', password='LocalTest!Password42', first_name='Test'
        )
        cls.admin = get_user_model().objects.create_user(
            username='admin', email='admin@example.test', password='LocalTest!Password42'
        )
        cls.admin.groups.add(Group.objects.create(name='Admin'))

    def test_all_feature_pages_require_login(self):
        for url in ['/', '/accounts/', '/resources/', '/reporting/', '/sandbox/', '/audit/', '/notifications/']:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), reverse('accounts:login') + '?next=' + url, fetch_redirect_response=False)

    def test_login_returns_dashboard(self):
        response = self.client.post(reverse('accounts:login'), {'username':'intern', 'password':'LocalTest!Password42'})
        self.assertRedirects(response, '/')
        self.assertContains(self.client.get('/'), 'Welcome, Test.')

    def test_external_next_cannot_redirect_login_off_site(self):
        response = self.client.post(reverse('accounts:login'), {
            'username':'intern', 'password':'LocalTest!Password42', 'next':'https://untrusted.example/'
        })
        self.assertRedirects(response, '/')

    def test_intern_cannot_open_admin_features(self):
        self.client.force_login(self.intern)
        for url in ['/accounts/','/audit/']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_admin_group_can_open_admin_features(self):
        self.client.force_login(self.admin)
        for url in ['/accounts/','/audit/']:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_deactivation_blocks_existing_session(self):
        self.client.force_login(self.intern)
        self.intern.is_active = False
        self.intern.save(update_fields=['is_active'])
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_logout_requires_post_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.intern)
        self.assertEqual(client.get(reverse('accounts:logout')).status_code, 405)
        self.assertEqual(client.post(reverse('accounts:logout')).status_code, 403)
        client.get('/')
        token = client.cookies['csrftoken'].value
        response = client.post(reverse('accounts:logout'), {'csrfmiddlewaretoken':token})
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('_auth_user_id', client.session)

    def test_private_media_has_no_direct_django_route(self):
        self.client.force_login(self.intern)
        self.assertEqual(self.client.get('/media/guessed-file.pdf').status_code, 404)

    def test_health_checks_database(self):
        self.assertJSONEqual(self.client.get('/health/').content, {'status':'ok'})
