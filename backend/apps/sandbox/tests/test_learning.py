from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.sandbox.models import LearningModule, ModuleProgress, TrainingLink


class LearningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def account(name, role):
            user = User.objects.create_user(name, email=f'{name}@example.test')
            user.groups.add(Group.objects.get_or_create(name=role)[0])
            return user

        cls.admin = account('admin', 'Admin')
        cls.mentor = account('mentor', 'Mentor')
        cls.intern = account('intern', 'Intern')
        cls.other = account('other', 'Intern')

    def send(self, user, name, /, *args, expect=200, **values):
        self.client.force_login(user)
        response = self.client.post(reverse(f'sandbox:{name}', args=args), values)
        self.assertEqual(response.status_code, expect, response.content[:300])
        return response.json() if expect in (200, 400, 409) else None

    def data(self, user):
        self.client.force_login(user)
        return self.client.get(reverse('sandbox:data')).json()

    def module(self, **values):
        return {'code': 'x1', 'title': 'Extra', 'level': 'beginner', 'status': 'published', 'order': 1, 'outline': ['One', 'Two'], **values}

    def codes(self, level='beginner'):
        return list(LearningModule.objects.filter(level=level).values_list('code', flat=True))

    def test_starting_curriculum(self):
        data = self.data(self.intern)
        self.assertEqual([m['code'] for m in data['modules'] if m['level'] == 'Beginner'], [f'B{n}' for n in range(1, 8)])
        self.assertEqual(len(data['modules']), 19)
        self.assertEqual([link['name'] for link in data['links']], ['eTap Intern Sandbox'])

    def test_interns_see_published_modules_only(self):
        saved = self.send(self.admin, 'module_create', **self.module())['saved']
        self.assertIn(saved, [m['id'] for m in self.data(self.intern)['modules']])
        for status in ('draft', 'archived'):
            version = LearningModule.objects.get(pk=saved).version
            self.send(self.admin, 'module_save', saved, **self.module(status=status, version=version))
            self.assertNotIn(saved, [m['id'] for m in self.data(self.intern)['modules']])
            self.send(self.intern, 'progress', saved, step='One', expect=404)

    def test_only_admins_change_content(self):
        module, link = LearningModule.objects.first(), TrainingLink.objects.get()
        for user in (self.intern, self.mentor):
            self.send(user, 'module_create', expect=403, **self.module())
            self.send(user, 'module_save', module.pk, expect=403, **self.module())
            self.send(user, 'module_action', module.pk, action='archive', expect=403)
            self.send(user, 'link_create', expect=403)
            self.send(user, 'link_delete', link.pk, expect=403)
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.get(reverse('sandbox:data')).status_code, 403)
        self.send(self.mentor, 'progress', module.pk, expect=403)

    def test_order_and_actions(self):
        saved = self.send(self.admin, 'module_create', **self.module(order=2))['saved']
        self.assertEqual(self.codes()[:3], ['B1', 'X1', 'B2'])
        self.send(self.admin, 'module_action', saved, action='down')
        self.assertEqual(self.codes()[:3], ['B1', 'B2', 'X1'])
        self.send(self.admin, 'module_action', saved, action='up')
        self.send(self.admin, 'module_action', saved, action='up')
        self.send(self.admin, 'module_action', saved, action='up')
        self.assertEqual(self.codes()[:3], ['X1', 'B1', 'B2'])
        self.send(self.admin, 'module_save', saved, **self.module(level='advanced', order=99, version=1))
        self.assertEqual(self.codes('advanced')[-1], 'X1')
        self.send(self.admin, 'module_action', saved, action='archive')
        self.assertEqual(LearningModule.objects.get(pk=saved).status, 'archived')
        actions = AuditEvent.objects.filter(target_type='learning module').values_list('action', flat=True)
        self.assertEqual(sorted(actions), ['archive', 'create', 'update'])

    def test_validation_and_stale_edits(self):
        for values in ({'code': 'b1'}, {'code': 'a b'}, {'title': ''}, {'outline': []}, {'outline': ['Same', 'Same']},
                       {'resources': ['javascript:alert(1)']}):
            with self.subTest(values=values):
                self.send(self.admin, 'module_create', expect=400, **self.module(**values))
        saved = self.send(self.admin, 'module_create', **self.module())['saved']
        self.send(self.admin, 'module_save', saved, **self.module(title='New', version=1))
        self.send(self.admin, 'module_save', saved, expect=409, **self.module(title='Stale', version=1))
        self.assertEqual(LearningModule.objects.get(pk=saved).title, 'New')

    def test_progress_is_personal_and_admins_see_it(self):
        saved = self.send(self.admin, 'module_create', **self.module())['saved']
        self.send(self.intern, 'progress', saved, step=['Two', 'Invented'])
        self.send(self.intern, 'progress', saved, step=['Two', 'One'])
        self.assertEqual(ModuleProgress.objects.get().steps, ['One', 'Two'])
        self.assertEqual(self.data(self.intern)['progress']['checks'], {str(saved): ['One', 'Two']})
        self.assertNotIn('interns', self.data(self.intern))
        self.assertEqual(self.data(self.other)['progress']['checks'], {})
        records = {row['name']: row['checks'] for row in self.data(self.admin)['interns']}
        self.assertEqual(records, {'intern': {str(saved): ['One', 'Two']}, 'other': {}})

    def test_links(self):
        values = {'name': 'Docs', 'url': 'https://example.test/', 'description': 'D', 'instructions': 'I'}
        self.send(self.admin, 'link_create', expect=400, **{**values, 'url': 'javascript:alert(1)'})
        self.send(self.admin, 'link_create', **values)
        link = TrainingLink.objects.latest('pk')
        self.send(self.admin, 'link_save', link.pk, **{**values, 'name': 'Guides'})
        self.assertEqual([row['name'] for row in self.data(self.intern)['links']], ['eTap Intern Sandbox', 'Guides'])
        self.send(self.admin, 'link_delete', link.pk)
        self.assertEqual(TrainingLink.objects.count(), 1)
