from django import forms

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
    interns = forms.ModelMultipleChoiceField(queryset=None, label='Assigned interns',
                                             help_text='Select one or more interns.')

    class Meta(TaskFieldsForm.Meta):
        fields = ('interns', *TaskFieldsForm.Meta.fields)

    def __init__(self, *args, interns, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['interns'].queryset = interns
        self.fields['interns'].label_from_instance = lambda user: user.get_full_name() or user.username


class ActivityForm(TaskFieldsForm):
    class Meta(TaskFieldsForm.Meta):
        fields = ('title', 'description', 'priority', 'work_date', 'due_date')


class ProgressForm(forms.ModelForm):
    class Meta:
        model = TaskActivity
        fields = ('status', 'remarks', 'issues', 'completion_notes')
        widgets = {field: forms.Textarea(attrs={'rows': 2}) for field in ('remarks', 'issues', 'completion_notes')}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['status'].required = True


class FeedbackForm(forms.Form):
    remarks = forms.CharField(label='Feedback', max_length=3000, widget=forms.Textarea(attrs={'rows': 3}))
