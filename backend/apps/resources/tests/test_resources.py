from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from ..models import Resource


class ResourceLibraryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.administrator = get_user_model().objects.create_user('resource_admin', email='resource-admin@example.test')
        cls.administrator.groups.add(Group.objects.create(name='Admin'))
        cls.intern = get_user_model().objects.create_user('resource_intern', email='resource-intern@example.test')

    def setUp(self):
        temporary_media = TemporaryDirectory()
        self.addCleanup(temporary_media.cleanup)
        settings_override = override_settings(MEDIA_ROOT=temporary_media.name)
        settings_override.enable()
        self.addCleanup(settings_override.disable)

    def test_administrator_publishes_a_guide_to_the_intern_library(self):
        self.client.force_login(self.administrator)
        self.assertContains(self.client.get(reverse('resources:home')), 'Resource Management')
        response = self.client.post(reverse('resources:create'), {
            'title': 'Monitoring guide',
            'description': 'Getting started with metrics.',
            'kind': Resource.Kind.GUIDE,
            'guide': 'Check the dashboard before responding.\n<tag>',
            'is_published': 'on',
        })
        self.assertRedirects(response, reverse('resources:home'))
        resource = Resource.objects.get(title='Monitoring guide')
        self.assertTrue(resource.is_published)

        self.client.force_login(self.intern)
        self.assertContains(self.client.get(reverse('resources:home')), resource.title)
        response = self.client.get(reverse('resources:detail', args=[resource.pk]))
        self.assertContains(response, 'Check the dashboard before responding.')
        self.assertContains(response, '&lt;tag&gt;')

    def test_drafts_and_management_are_private_to_administrators(self):
        draft = Resource.objects.create(title='Private draft', kind=Resource.Kind.LINK, link='https://example.test/')
        home = reverse('resources:home')
        detail = reverse('resources:detail', args=[draft.pk])
        edit = reverse('resources:edit', args=[draft.pk])

        self.client.force_login(self.administrator)
        self.assertContains(self.client.get(home, {'status': 'draft'}), draft.title)
        self.assertContains(self.client.get(detail), draft.title)

        self.client.force_login(self.intern)
        self.assertNotContains(self.client.get(home, {'status': 'draft'}), draft.title)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(reverse('resources:create')).status_code, 403)
        self.assertEqual(self.client.get(edit).status_code, 403)
        self.assertEqual(self.client.post(edit, {'is_published': 'on'}).status_code, 403)
        draft.refresh_from_db()
        self.assertFalse(draft.is_published)

    def test_documents_download_as_attachments_for_authorized_users(self):
        self.client.force_login(self.administrator)
        response = self.client.post(reverse('resources:create'), {
            'title': 'Runbook',
            'kind': Resource.Kind.DOCUMENT,
            'document': SimpleUploadedFile('runbook.txt', b'Check the dashboard.'),
            'is_published': 'on',
        })
        self.assertRedirects(response, reverse('resources:home'))
        resource = Resource.objects.get(title='Runbook')
        download = reverse('resources:download', args=[resource.pk])

        self.client.logout()
        self.assertRedirects(self.client.get(download), reverse('accounts:login') + '?next=' + download, fetch_redirect_response=False)

        self.client.force_login(self.intern)
        response = self.client.get(download)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/octet-stream')
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="runbook.txt"')
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        self.assertEqual(b''.join(response.streaming_content), b'Check the dashboard.')
        self.assertEqual(self.client.get(resource.document.url).status_code, 404)

        self.client.force_login(self.administrator)
        response = self.client.post(reverse('resources:edit', args=[resource.pk]), {
            'title': resource.title,
            'kind': Resource.Kind.DOCUMENT,
        })
        self.assertRedirects(response, reverse('resources:home'))
        self.assertEqual(self.client.get(download).status_code, 200)
        self.client.force_login(self.intern)
        self.assertEqual(self.client.get(download).status_code, 404)

    def test_edit_retains_an_existing_document_and_replacement_cleans_it_up(self):
        self.client.force_login(self.administrator)
        resource = Resource.objects.create(
            title='Checklist',
            kind=Resource.Kind.DOCUMENT,
            document=SimpleUploadedFile('checklist.txt', b'Original'),
        )
        original_name = resource.document.name
        storage = resource.document.storage
        edit = reverse('resources:edit', args=[resource.pk])
        data = {'title': 'Updated checklist', 'kind': Resource.Kind.DOCUMENT}

        self.assertRedirects(self.client.post(edit, data), reverse('resources:home'))
        resource.refresh_from_db()
        self.assertEqual(resource.document.name, original_name)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(edit, {**data, 'document': SimpleUploadedFile('checklist.txt', b'New')})
            self.assertRedirects(response, reverse('resources:home'))
        resource.refresh_from_db()
        self.assertNotEqual(resource.document.name, original_name)
        self.assertFalse(storage.exists(original_name))
        self.assertTrue(storage.exists(resource.document.name))

    def test_resources_require_matching_content_and_valid_file_or_url(self):
        self.client.force_login(self.administrator)
        create = reverse('resources:create')
        for kind, data, field in (
            (Resource.Kind.GUIDE, {}, 'guide'),
            (Resource.Kind.LINK, {'link': 'ftp://example.test/file'}, 'link'),
            (Resource.Kind.DOCUMENT, {'document': SimpleUploadedFile('bad.html', b'hello')}, 'document'),
        ):
            with self.subTest(kind=kind):
                response = self.client.post(create, {'title': 'Invalid resource', 'kind': kind, **data})
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context['form'].errors)
        self.assertFalse(Resource.objects.exists())

    def test_intern_search_filters_by_title_description_and_type(self):
        Resource.objects.create(
            title='Metrics reference', description='Monitoring fundamentals', kind=Resource.Kind.LINK,
            link='https://example.test/', is_published=True,
        )
        Resource.objects.create(title='Monitoring guide', kind=Resource.Kind.GUIDE, guide='Read this', is_published=True)
        self.client.force_login(self.intern)
        response = self.client.get(reverse('resources:home'), {'q': 'monitoring', 'kind': 'link'})
        self.assertContains(response, 'Metrics reference')
        self.assertNotContains(response, 'Monitoring guide')
