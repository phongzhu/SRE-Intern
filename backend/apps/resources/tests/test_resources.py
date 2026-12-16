from io import BytesIO
from zipfile import ZipFile
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from ..models import Resource, ResourceType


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

    def test_link_action_opens_external_site_and_document_preview_respects_visibility(self):
        link = Resource.objects.create(
            title='Reference site', kind=Resource.Kind.LINK,
            link='https://example.test/reference', is_published=True,
        )
        document = Resource.objects.create(
            title='Previewable document', kind=Resource.Kind.DOCUMENT,
            document=SimpleUploadedFile('preview.txt', b'<script>plain text</script>'),
            is_published=True,
        )
        preview = reverse('resources:preview', args=[document.pk])
        self.client.force_login(self.intern)
        response = self.client.get(reverse('resources:home'))
        self.assertContains(response, f'href="{link.link}" target="_blank" rel="noopener noreferrer"')
        self.assertContains(self.client.get(reverse('resources:detail', args=[document.pk])), f'src="{preview}"')
        response = self.client.get(preview)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/plain; charset=utf-8')
        self.assertEqual(response['Content-Disposition'], 'inline; filename="preview.txt"')
        self.assertEqual(response['X-Frame-Options'], 'SAMEORIGIN')
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(b''.join(response.streaming_content), b'<script>plain text</script>')
        document.is_published = False
        document.save(update_fields=('is_published',))
        self.assertEqual(self.client.get(preview).status_code, 404)

    def test_word_document_has_inline_text_and_admin_replacement_controls(self):
        file = BytesIO()
        with ZipFile(file, 'w') as package:
            package.writestr('word/document.xml', '<document><p><t>Incident checklist</t></p></document>')
        resource = Resource.objects.create(
            title='Office document', kind=Resource.Kind.DOCUMENT,
            document=SimpleUploadedFile('checklist.docx', file.getvalue()), is_published=True,
        )
        detail = reverse('resources:detail', args=[resource.pk])
        self.client.force_login(self.administrator)
        response = self.client.get(detail)
        self.assertContains(response, 'Incident checklist')
        self.assertContains(response, 'Edit resource')
        self.assertNotContains(response, 'Replace file')
        editor = self.client.get(reverse('resources:edit', args=[resource.pk]))
        self.assertContains(editor, 'Preview current file')
        self.assertContains(editor, 'Replace file')

        self.client.force_login(self.intern)
        response = self.client.get(detail)
        self.assertContains(response, 'Incident checklist')
        self.assertNotContains(response, 'Replace file')

    def test_remove_type_requires_current_review_and_moves_compatible_resources(self):
        source = ResourceType.objects.create(name='Old runbooks', content_kind='guide')
        destination = ResourceType.objects.create(name='New runbooks', content_kind='guide')
        wrong_kind = ResourceType.objects.create(name='External sites', content_kind='link')
        resource = Resource.objects.create(title='Review checklist', kind='guide', resource_type=source.name, guide='Checklist')
        self.client.force_login(self.intern)
        path = reverse('resources:remove_type', args=(source.pk,))
        self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(self.administrator)
        review = self.client.get(path)
        self.assertContains(review, resource.title)
        token = review.context['confirmation']
        result = self.client.post(path, {'confirmation': token, 'action': 'move', 'replacement': wrong_kind.pk})
        self.assertEqual(result.status_code, 400)
        another = Resource.objects.create(title='New checklist', kind='guide', resource_type=source.name, guide='More')
        result = self.client.post(path, {'confirmation': token, 'action': 'delete_resources'})
        self.assertEqual(result.status_code, 409)
        self.assertContains(result, another.title, status_code=409)
        token = result.context['confirmation']
        self.assertRedirects(self.client.post(path, {
            'confirmation': token, 'action': 'move', 'replacement': destination.pk,
        }), reverse('resources:manage_types'))
        self.assertFalse(ResourceType.objects.filter(pk=source.pk).exists())
        self.assertEqual(Resource.objects.filter(resource_type=destination.name).count(), 2)

    def test_confirmed_removal_deletes_linked_file_after_commit(self):
        source = ResourceType.objects.create(name='Old files', content_kind='document')
        resource = Resource.objects.create(title='Old file', kind='document', resource_type=source.name,
                                           document=SimpleUploadedFile('old.txt', b'Example'))
        storage, name = resource.document.storage, resource.document.name
        self.client.force_login(self.administrator)
        path = reverse('resources:remove_type', args=(source.pk,))
        review = self.client.get(path)
        self.assertContains(review, 'old.txt')
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(path, {
                'confirmation': review.context['confirmation'], 'action': 'delete_resources',
            })
        self.assertRedirects(response, reverse('resources:manage_types'))
        self.assertFalse(storage.exists(name))
        self.assertFalse(Resource.objects.filter(pk=resource.pk).exists())

    def test_mentor_resource_follows_assignment_and_keeps_drafts_private(self):
        users = get_user_model().objects
        mentor = users.create_user('mentor1', email='mentor1@example.test')
        other = users.create_user('mentor2', email='mentor2@example.test')
        mentors = Group.objects.get_or_create(name='Mentor')[0]
        mentors.user_set.add(mentor, other)
        peer = users.create_user('peer', email='peer@example.test', mentor=other)
        interns = Group.objects.get_or_create(name='Intern')[0]
        interns.user_set.add(self.intern, peer)
        self.intern.mentor = mentor
        self.intern.save(update_fields=['mentor'])
        home = reverse('resources:home')
        create = reverse('resources:create')
        self.client.force_login(mentor)
        self.assertContains(self.client.get(home), 'Add a resource')
        self.assertContains(self.client.get(create), 'All assigned interns')
        self.assertEqual(self.client.get(reverse('resources:manage_types')).status_code, 403)
        data = {'title': 'Mentor handbook', 'kind': 'document', 'mentor': other.pk}
        self.assertRedirects(self.client.post(create, {
            **data, 'document': SimpleUploadedFile('notes.txt', b'notes'),
        }), home)
        resource = Resource.objects.get(title=data['title'])
        self.assertEqual(resource.mentor, mentor)
        edit = reverse('resources:edit', args=[resource.pk])
        urls = [reverse('resources:' + action, args=[resource.pk]) for action in ('detail', 'download', 'preview')]
        self.client.force_login(self.administrator)
        self.assertContains(self.client.get(home), resource.title)
        self.client.force_login(self.intern)
        self.assertNotContains(self.client.get(home), resource.title)
        self.assertEqual(self.client.get(urls[0]).status_code, 404)
        self.client.force_login(mentor)
        self.assertRedirects(self.client.post(edit, {**data, 'is_published': 'on'}), home)
        self.assertTrue(self.intern.portal_notifications.filter(notification__message=resource.title).exists())
        self.assertFalse(peer.portal_notifications.filter(notification__message=resource.title).exists())
        for user in (mentor, self.administrator, self.intern):
            self.client.force_login(user)
            self.assertContains(self.client.get(home), resource.title)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, 200)
        for user in (other, peer):
            self.client.force_login(user)
            self.assertNotContains(self.client.get(home), resource.title)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(other)
        self.assertEqual(self.client.post(edit, data).status_code, 404)
        self.assertNotContains(self.client.get(create), resource.title)
        self.intern.mentor = other
        self.intern.save(update_fields=['mentor'])
        self.client.force_login(self.intern)
        self.assertEqual(self.client.get(urls[1]).status_code, 404)

    def test_selected_mentor_audience(self):
        users = get_user_model().objects
        mentor = users.create_user('author', email='author@example.test')
        Group.objects.get_or_create(name='Mentor')[0].user_set.add(mentor)
        peer = users.create_user('peer', email='peer@example.test', mentor=mentor)
        outsider = users.create_user('unassigned', email='outside@example.test')
        self.intern.mentor = mentor
        self.intern.save(update_fields=['mentor'])
        Group.objects.get_or_create(name='Intern')[0].user_set.add(self.intern, peer, outsider)
        self.client.force_login(mentor)
        create = reverse('resources:create')
        self.assertNotContains(self.client.get(create), 'unassigned')
        data = {'title': 'Private guide', 'kind': 'guide', 'guide': 'Read this',
                'audience': 'selected', 'is_published': 'on'}
        for ids in ([], [outsider.pk]):
            response = self.client.post(create, {**data, 'selected_interns': ids})
            self.assertIn('selected_interns', response.context['form'].errors)
        self.assertEqual(self.client.post(create, {**data, 'selected_interns': [self.intern.pk]}).status_code, 302)
        resource = Resource.objects.get(title=data['title'])
        detail = reverse('resources:detail', args=[resource.pk])
        edit = reverse('resources:edit', args=[resource.pk])
        self.assertTrue(self.intern.portal_notifications.filter(notification__message=resource.title).exists())
        self.assertFalse(peer.portal_notifications.filter(notification__message=resource.title).exists())
        for user in (self.intern, self.administrator):
            self.client.force_login(user)
            self.assertEqual(self.client.get(detail).status_code, 200)
        self.client.force_login(peer)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertNotContains(self.client.get(reverse('resources:home')), resource.title)
        self.client.force_login(mentor)
        self.assertEqual(self.client.post(edit, {**data, 'audience': 'all'}).status_code, 302)
        self.assertFalse(resource.selected_interns.exists())
        self.client.force_login(peer)
        self.assertEqual(self.client.get(detail).status_code, 200)
