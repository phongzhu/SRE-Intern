from django import forms
from django.core.validators import FileExtensionValidator

from apps.resources.models import DOCUMENT_EXTENSIONS, MAX_DOCUMENT_SIZE

from .models import Task, TaskActivity


class TaskFieldsForm(forms.ModelForm):
    subtasks = forms.CharField(required=False, max_length=8000, help_text='Enter one subtask per line.',
                               widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Add subtasks (optional)'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'kind' in self.fields:
            choices = Task.kind_choices()
            if self.instance.kind and self.instance.kind not in dict(choices):
                choices.append((self.instance.kind, self.instance.kind + ' (previous type)'))
            self.fields['kind'] = forms.ChoiceField(
                label='Task type', choices=[('', 'No type'), *choices], required=False,
            )
        self.initial['subtasks'] = '\n'.join(item['title'] for item in self.instance.subtasks)
        if self.is_bound and 'start_date' not in self.data:
            self.data = self.data.copy()
            self.data['start_date'] = self.instance.start_date or self.data.get('work_date')

    def clean_subtasks(self):
        titles = [line.strip() for line in self.cleaned_data['subtasks'].splitlines() if line.strip()]
        if len(set(titles)) != len(titles):
            raise forms.ValidationError('Give each subtask a different name.')
        if len(titles) > 50 or any(len(title) > 160 for title in titles):
            raise forms.ValidationError('Use up to 50 subtasks with 160 characters each.')
        done = {item['title'] for item in self.instance.subtasks if item['done']}
        return [{'title': title, 'done': title in done} for title in titles]

    class Meta:
        model = Task
        fields = ('title', 'description', 'kind', 'work_date', 'start_date', 'start_time', 'due_date', 'end_time', 'subtasks')
        labels = {'work_date': 'Date given', 'due_date': 'End date (optional)', 'kind': 'Task type'}
        widgets = {
            'start_time': forms.TimeInput(format='%H:%M', attrs={'type': 'time'}),
            'end_time': forms.TimeInput(format='%H:%M', attrs={'type': 'time'}),
            'start_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'work_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'due_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 4}),
        }

    def clean(self):
        data = super().clean()
        start = data.get('start_date')
        if start and data.get('work_date') and start < data['work_date']:
            self.add_error('start_date', 'Start date cannot be before the date given.')
        end = data.get('due_date')
        if data.get('end_time') and not end:
            self.add_error('end_time', 'Choose an end date for this time.')
        elif start and start == end and data.get('start_time') and data.get('end_time'):
            if data['end_time'] <= data['start_time']:
                self.add_error('end_time', 'End time must be after start time on the same day.')
        if start and end and end < start:
            self.add_error('due_date', 'End date cannot be before the start date.')
        return data


class AssignmentForm(TaskFieldsForm):
    interns = forms.ModelMultipleChoiceField(queryset=None, widget=forms.CheckboxSelectMultiple,
                                             label='Assigned interns',
                                             help_text='Select one or more interns.')

    class Meta(TaskFieldsForm.Meta):
        fields = ('title', 'description', 'interns', 'kind', 'work_date', 'start_date', 'start_time', 'due_date', 'end_time', 'subtasks')
        labels = {**TaskFieldsForm.Meta.labels, 'description': 'Description (optional)'}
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
        fields = ('title', 'description', 'kind', 'work_date', 'start_date', 'start_time', 'due_date', 'end_time', 'subtasks')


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

    def __init__(self, *args, task, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['status'].required = True
        if task.subtasks:
            self.fields['finished'] = forms.MultipleChoiceField(
                label='Subtasks', required=False, widget=forms.CheckboxSelectMultiple,
                choices=[(item['title'], item['title']) for item in task.subtasks],
                initial=[item['title'] for item in task.subtasks if item['done']],
            )
            self.order_fields(['status', 'finished'])


class CommentForm(forms.Form):
    remarks = forms.CharField(label='Comment', max_length=3000, widget=forms.Textarea(attrs={'rows': 3}))
