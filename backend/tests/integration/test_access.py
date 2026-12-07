from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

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
        self.assertContains(self.client.get('/'), ', Test.</h1>')

    def test_dashboard_limits_intern_account_activity_to_administrators(self):
        pending_intern = get_user_model().objects.create_user(
            username='pending-intern', email='pending@example.test', first_name='Pending', last_name='Intern',
        )
        self.intern.last_login = timezone.now()
        self.intern.save(update_fields=['last_login'])

        self.client.force_login(self.admin)
        response = self.client.get('/')
        self.assertEqual(response.context['account_counts'], {
            'active': 2, 'recently_signed_in': 1, 'awaiting_sign_in': 1,
        })
        self.assertEqual(list(response.context['accounts_awaiting_sign_in']), [pending_intern])
        self.assertContains(response, 'Pending Intern')
        self.assertContains(response, reverse('accounts:edit_user', args=[pending_intern.pk]))
        self.assertContains(response, 'Batch 2026')

        self.client.force_login(self.intern)
        response = self.client.get('/')
        self.assertContains(response, 'My recent activity')
        self.assertContains(response, 'Signed in to the portal')
        self.assertNotContains(response, 'Pending Intern')
        self.assertNotContains(response, 'Batch 2026')
        self.assertNotContains(response, 'id="activity-search"')

    def test_admin_searches_and_sorts_recent_activity_before_the_limit(self):
        users = get_user_model()
        now = timezone.now()
        users.objects.create_user(
            'alice', email='alice@example.test', first_name='alice', middle_name='Marie', last_name='Lopez',
            date_joined=now - timedelta(days=2), last_login=now - timedelta(hours=1),
        )
        users.objects.create_user(
            'bob', email='bob@example.test', first_name='Bob', last_name='Lopez',
            date_joined=now - timedelta(days=5), last_login=now - timedelta(hours=2),
        )
        users.objects.bulk_create([
            users(username=f'new-intern-{i}', email=f'new-intern-{i}@example.test', date_joined=now)
            for i in range(20)
        ])
        self.client.force_login(self.admin)

        expectations = {
            'newest': ('alice Marie Lopez', 'Signed in'),
            'oldest': ('Bob Lopez', 'Account created'),
            'name-asc': ('alice Marie Lopez', 'Signed in'),
            'name-desc': ('Bob Lopez', 'Signed in'),
        }
        for order, expected in expectations.items():
            with self.subTest(order=order):
                response = self.client.get('/', {'activity_q': 'Lopez', 'activity_sort': order})
                events = list(response.context['recent_activity'])
                self.assertEqual(len(events), 4)
                self.assertEqual((events[0]['account'], events[0]['label']), expected)

        response = self.client.get('/', {'activity_sort': 'oldest'})
        self.assertEqual(list(response.context['recent_activity'])[0]['account'], 'Bob Lopez')

        response = self.client.get('/', {'activity_q': 'Alice Lopez signed in'})
        self.assertEqual(
            [(event['account'], event['label']) for event in response.context['recent_activity']],
            [('alice Marie Lopez', 'Signed in')],
        )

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
