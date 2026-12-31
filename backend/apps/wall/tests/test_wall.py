import json

from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.wall.models import Comment, Post, PostReport


class WallTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def account(name, role):
            user = User.objects.create_user(name, email=f'{name}@example.test', first_name=name.title(), last_name='Surname')
            user.groups.add(Group.objects.get_or_create(name=role)[0])
            return user

        cls.admin = account('admin', 'Admin')
        cls.mentor = account('mentor', 'Mentor')
        cls.intern = account('intern', 'Intern')
        cls.other = account('other', 'Intern')

    def send(self, user, name, *args, status=200, **values):
        self.client.force_login(user)
        response = self.client.post(reverse(f'wall:{name}', args=args), values)
        self.assertEqual(response.status_code, status, response.content[:300])
        return response.json() if status in (200, 400, 409) else None

    def data(self, user):
        self.client.force_login(user)
        return self.client.get(reverse('wall:data')).json()

    def publish(self, user=None, **values):
        values = {'category': 'concerns', 'title': 'Lab time', 'message': 'More time please', **values}
        self.send(user or self.intern, 'create', **values)
        return Post.objects.latest('pk')

    def test_everyone_sees_a_saved_post(self):
        self.publish()
        for user in (self.admin, self.mentor, self.other):
            row = self.data(user)['posts'][0]
            self.assertEqual((row['title'], row['name'], row['status'], row['own']), ('Lab time', 'Intern Surname', 'Unaddressed', False))
        self.assertTrue(self.data(self.intern)['posts'][0]['own'])

    def test_anonymous_author_is_never_revealed(self):
        post = self.publish()
        self.send(self.intern, 'comment', post.pk, message='Named at first')
        self.send(self.intern, 'save', post.pk, category='concerns', title='Lab time', message='Edited', anonymous='on')
        self.send(self.intern, 'comment', post.pk, message='More detail')
        self.send(self.other, 'report', post.pk, reason='Unsure')
        self.send(self.admin, 'moderate', post.pk, action='pin')
        for user in (self.admin, self.mentor, self.other):
            body = json.dumps(self.data(user)['posts'])
            self.assertNotIn('Intern Surname', body)
            self.assertEqual(body.count('"Anonymous Intern"'), 3)
            home = self.client.get('/')
            self.assertContains(home, 'Anonymous Intern')
        self.send(self.intern, 'delete', post.pk)
        events = AuditEvent.objects.filter(module=AuditEvent.Module.WALL)
        self.assertEqual({event.actor for event in events}, {self.admin})

    def test_only_interns_post_anonymously(self):
        for user in (self.mentor, self.admin):
            self.assertFalse(self.publish(user, anonymous='on').anonymous)

    def test_only_the_author_edits_or_deletes(self):
        post = self.publish()
        values = {'category': 'general', 'title': 'Changed', 'message': 'Changed'}
        for user in (self.other, self.mentor, self.admin):
            self.send(user, 'save', post.pk, status=404, **values)
            self.send(user, 'delete', post.pk, status=404)
        self.send(self.intern, 'save', post.pk, **values)
        post.refresh_from_db()
        self.assertEqual((post.title, post.status), ('Changed', ''))

    def test_moderation_by_role(self):
        post = self.publish()
        for action in ('pin', 'hide', 'remove', 'dismiss'):
            for user in (self.intern, self.mentor):
                self.send(user, 'moderate', post.pk, action=action, status=403)
        self.send(self.other, 'moderate', post.pk, action='address', status=403)
        self.send(self.mentor, 'moderate', post.pk, action='reviewing')
        self.send(self.mentor, 'moderate', post.pk, action='reviewing', status=409)
        self.send(self.admin, 'moderate', post.pk, action='address')
        self.send(self.admin, 'moderate', post.pk, action='nonsense', status=409)
        data = self.send(self.admin, 'moderate', post.pk, action='hide')
        self.assertEqual(data['posts'], [])
        self.assertEqual([event['action'] for event in data['history']], ['Post hidden', 'Feedback addressed', 'Feedback under review'])
        self.assertEqual(self.data(self.intern), {'posts': [], 'history': []})
        self.send(self.intern, 'comment', post.pk, message='Hidden', status=404)
        self.send(self.admin, 'moderate', self.publish().pk, action='remove')
        self.assertEqual(Post.objects.count(), 1)

    def test_reports_reach_admins_only(self):
        post = self.publish()
        self.send(self.intern, 'report', post.pk, reason='Own post', status=403)
        self.send(self.other, 'report', post.pk, reason='First')
        self.send(self.other, 'report', post.pk, reason='Advertising')
        self.assertEqual(self.data(self.admin)['posts'][0]['report'], 'Advertising')
        for user in (self.intern, self.mentor):
            self.assertEqual(self.data(user)['posts'][0]['report'], '')
        self.send(self.admin, 'moderate', post.pk, action='dismiss')
        self.assertEqual(self.data(self.admin)['posts'][0]['report'], '')
        self.send(self.other, 'report', post.pk, reason='Again')
        self.assertEqual(PostReport.objects.count(), 2)

    def test_comment_validation(self):
        post, elsewhere = self.publish(), self.publish()
        self.send(self.other, 'comment', post.pk, message=' ', status=400)
        self.send(self.other, 'comment', post.pk, message='x' * 1601, status=400)
        self.send(self.other, 'comment', post.pk, message='a\r\n' * 798 + 'a\r\nb')
        first = Comment.objects.get()
        self.send(self.mentor, 'comment', elsewhere.pk, message='Reply', parent=first.pk, status=400)
        self.send(self.mentor, 'comment', post.pk, message='Reply', parent=first.pk)
        self.send(self.other, 'create', category='nope', title='T', message='M', status=400)

    def test_signed_out_visitors_are_sent_to_sign_in(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('wall:data')).status_code, 302)
        self.assertEqual(self.client.post(reverse('wall:create')).status_code, 302)
