from django import forms

from ..models import DOCUMENT_EXTENSIONS, MAX_DOCUMENT_SIZE, Resource


class ResourceForm(forms.ModelForm):
    class Meta:
        model = Resource
        fields = ('title', 'description', 'kind', 'guide', 'document', 'link', 'is_published')
        labels = {'guide': 'Guide text', 'link': 'Web address', 'is_published': 'Publish to the intern library'}
        widgets = {
            'guide': forms.Textarea(attrs={'rows': 9}),
            'document': forms.FileInput(attrs={'accept': ','.join(f'.{ext}' for ext in DOCUMENT_EXTENSIONS)}),
        }
        help_texts = {
            'description': 'A short summary to help interns find this resource.',
            'guide': 'Plain text. Line breaks are preserved.',
            'document': 'PDF, Office documents, text files, and images up to 9 MiB.',
            'is_published': 'Leave this unchecked to save a draft or unpublish a resource.',
        }

    def clean_document(self):
        document = self.cleaned_data['document']
        uploaded_file = self.files.get(self.add_prefix('document'))
        if uploaded_file and uploaded_file.size > MAX_DOCUMENT_SIZE:
            raise forms.ValidationError('Choose a file no larger than 9 MiB.')
        return document

    def clean(self):
        cleaned_data = super().clean()
        selected_field = cleaned_data.get('kind')
        if selected_field:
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
        return cleaned_data
