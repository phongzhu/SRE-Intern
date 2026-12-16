from django import forms
from django.core.validators import FileExtensionValidator

from apps.resources.models import DOCUMENT_EXTENSIONS, MAX_DOCUMENT_SIZE

from .models import Task, TaskActivity


class TaskFieldsForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ('title', 'description', 'kind', 'priority', 'work_date', 'due_date')
        widgets = {
            'work_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'due_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 4}),
        }

    def clean(self):
        data = super().clean()
        if data.get('work_date') and data.get('due_date') and data['due_date'] < data['work_date']:
            self.add_error('due_date', 'Choose a due date on or after the work date.')
        return data


class AssignmentForm(TaskFieldsForm):
    interns = forms.ModelMultipleChoiceField(queryset=None, widget=forms.CheckboxSelectMultiple,
                                             label='Assigned interns',
                                             help_text='Select one or more interns.')

    class Meta(TaskFieldsForm.Meta):
        fields = ('title', 'description', 'interns', 'kind', 'priority', 'work_date', 'due_date')
        labels = {'kind': 'Task type', 'description': 'Description (optional)', 'due_date': 'Due date (optional)'}
        widgets = {
            **TaskFieldsForm.Meta.widgets,
            'title': forms.TextInput(attrs={'placeholder': 'Enter a task title'}),
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Describe the work and expected outcome'}),
        }

    def __init__(self, *args, interns, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['interns'].queryset = interns
        self.fields['interns'].label_from_instance = lambda user: user.get_full_name() or user.username


class ActivityForm(TaskFieldsForm):
    class Meta(TaskFieldsForm.Meta):
        fields = ('title', 'description', 'priority', 'work_date', 'due_date')


class AttachmentInput(forms.FileInput):
    allow_multiple_selected = True


class AttachmentField(forms.FileField):
    widget = AttachmentInput

    def clean(self, data, initial=None):
        if not data:
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        if sum(file.size for file in files) > MAX_DOCUMENT_SIZE:
            raise forms.ValidationError('Choose files totaling 9 MB or less.')
        clean_file = super().clean
        return [clean_file(file) for file in files]


class ProgressForm(forms.ModelForm):
    attachments = AttachmentField(
        label='Attach photos or files', required=False, max_length=255,
        validators=[FileExtensionValidator(DOCUMENT_EXTENSIONS)],
        widget=AttachmentInput(attrs={'accept': ','.join('.' + ext for ext in DOCUMENT_EXTENSIONS),
                                      'aria-describedby': 'attachment-help'}),
        help_text='Select multiple images, PDFs, Office documents, text or CSV files. 9 MB total.',
    )

    class Meta:
        model = TaskActivity
        fields = ('status', 'remarks', 'issues', 'completion_notes')
        widgets = {field: forms.Textarea(attrs={'rows': 2}) for field in ('remarks', 'issues', 'completion_notes')}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['status'].required = True


class FeedbackForm(forms.Form):
    remarks = forms.CharField(label='Feedback', max_length=3000, widget=forms.Textarea(attrs={'rows': 3}))
