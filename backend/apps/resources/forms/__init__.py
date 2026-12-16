from django import forms

from apps.notifications.services.notifications import active_interns

from ..models import DOCUMENT_EXTENSIONS, MAX_DOCUMENT_SIZE, Resource, ResourceType


class ResourceForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.mentor_id:
            interns = self.fields['selected_interns']
            interns.queryset = active_interns().filter(
                mentor_id=self.instance.mentor_id,
            ).order_by('first_name', 'last_name', 'username')
            interns.label_from_instance = lambda user: user.get_full_name() or user.username
            if self.is_bound and 'audience' not in self.data:
                self.data = self.data.copy()
                self.data['audience'] = self.instance.audience
        else:
            self.fields.pop('audience')
            self.fields.pop('selected_interns')
        self._selected_type = None
        self.fields['resource_type'].required = False
        self.fields['resource_type'].choices = [('', 'Select a type')] + [
            (resource_type.name, resource_type.name)
            for resource_type in ResourceType.objects.all()
        ]

    class Meta:
        model = Resource
        fields = ('title', 'description', 'resource_type', 'guide', 'document', 'link', 'is_published', 'audience', 'selected_interns')
        labels = {
            'resource_type': 'Type',
            'guide': 'Guide text',
            'link': 'Web address',
            'is_published': 'Publish to the intern library',
        }
        widgets = {
            'selected_interns': forms.CheckboxSelectMultiple(),
            'is_published': forms.CheckboxInput(attrs={'role': 'switch'}),
            'resource_type': forms.Select(attrs={'required': True, 'data-resource-type': ''}),
            'guide': forms.Textarea(attrs={'rows': 9}),
            'document': forms.FileInput(attrs={'accept': ','.join(f'.{ext}' for ext in DOCUMENT_EXTENSIONS)}),
        }
        help_texts = {
            'description': 'A short summary to help interns find this resource.',
            'resource_type': 'Select a resource type. Use Add type to create another option.',
            'guide': 'Plain text. Line breaks are preserved.',
            'document': 'PDF, Office documents, text files, and images up to 9 MiB.',
            'is_published': 'Turn off to save as a draft or unpublish.',
        }

    def clean_resource_type(self):
        name = self.cleaned_data['resource_type']
        if not name:
            legacy_kind = self.data.get(self.add_prefix('kind'))
            if legacy_kind:
                self._selected_type = ResourceType.objects.filter(content_kind=legacy_kind).first()
                if self._selected_type:
                    return self._selected_type.name
        if not name:
            raise forms.ValidationError('Select a resource type.')
        self._selected_type = ResourceType.objects.filter(name=name).first()
        if not self._selected_type:
            raise forms.ValidationError('Select an available resource type.')
        return self._selected_type.name

    def clean_title(self):
        title = ' '.join(self.cleaned_data['title'].split())
        duplicate = Resource.objects.filter(title__iexact=title)
        if self.instance.pk:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise forms.ValidationError('A resource with this title already exists. Check the list beside this form.')
        return title

    def clean_document(self):
        document = self.cleaned_data['document']
        uploaded_file = self.files.get(self.add_prefix('document'))
        if uploaded_file and uploaded_file.size > MAX_DOCUMENT_SIZE:
            raise forms.ValidationError('Choose a file no larger than 9 MiB.')
        return document

    def clean(self):
        cleaned_data = super().clean()
        selected_field = self._selected_type.content_kind if self._selected_type else ''
        cleaned_data['kind'] = selected_field
        if selected_field:
            self.instance.kind = selected_field
            self.instance.resource_type = self._selected_type.name
            for field in ('guide', 'document', 'link'):
                if field != selected_field:
                    cleaned_data[field] = False if field == 'document' else ''
            if selected_field in cleaned_data and not cleaned_data[selected_field]:
                messages = {
                    'guide': 'Enter the guide text.',
                    'document': 'Choose a document to upload.',
                    'link': 'Enter a web address.',
                }
                self.add_error(selected_field, messages[selected_field])
        if cleaned_data.get('audience') == Resource.Audience.ALL:
            cleaned_data['selected_interns'] = []
        elif cleaned_data.get('audience') == Resource.Audience.SELECTED:
            if 'selected_interns' in cleaned_data and not cleaned_data['selected_interns']:
                self.add_error('selected_interns', 'Select at least one assigned intern.')
        return cleaned_data

    def save(self, commit=True):
        if self._selected_type:
            self.instance.resource_type = self._selected_type.name
            self.instance.kind = self._selected_type.content_kind
        return super().save(commit=commit)
