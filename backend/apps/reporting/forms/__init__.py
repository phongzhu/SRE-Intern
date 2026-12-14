from django import forms

from ..services.daily import weekly_accomplishments
from django.contrib.auth import get_user_model

from apps.sandbox.models import Environment
from ..models import Observation, WeeklyReport

User = get_user_model()


class ObservationForm(forms.ModelForm):
    def __init__(self, *args, intern=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['environment'].queryset = Environment.objects.none()
        self.fields['environment'].required = False
        if intern is not None:
            self.fields['environment'].queryset = Environment.objects.filter(assignments__intern=intern).distinct().order_by('name')

    observed_at = forms.DateTimeField(
        input_formats=('%Y-%m-%dT%H:%M',),
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
    )

    class Meta:
        model = Observation
        fields = ('observed_at', 'environment', 'tool', 'service', 'cpu_percent', 'memory_percent', 'period_minutes', 'notes', 'evidence')
        widgets = {'notes': forms.Textarea(attrs={'rows': 4}), 'evidence': forms.ClearableFileInput(attrs={'accept': '.png,.jpg,.jpeg,.webp,.pdf'})}
        help_texts = {'evidence': 'Optional screenshot or PDF evidence. Maximum 9 MB.'}

    def clean_evidence(self):
        evidence = self.cleaned_data.get('evidence')
        if evidence and evidence.size > 9 * 1024 * 1024:
            raise forms.ValidationError('Evidence must be smaller than 9 MB.')
        return evidence


class WeeklyReportForm(forms.ModelForm):
    class Meta:
        model = WeeklyReport
        fields = ('week_start', 'week_end', 'tasks_accomplished', 'technical_findings', 'skills_gained', 'challenges', 'next_steps')
        widgets = {
            'week_start': forms.DateInput(attrs={'type': 'date'}),
            'week_end': forms.DateInput(attrs={'type': 'date'}),
            'tasks_accomplished': forms.Textarea(attrs={'rows': 4}),
            'technical_findings': forms.Textarea(attrs={'rows': 4}),
            'skills_gained': forms.Textarea(attrs={'rows': 3}),
            'challenges': forms.Textarea(attrs={'rows': 3}),
            'next_steps': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['tasks_accomplished'].required = False
        self.fields['tasks_accomplished'].help_text = 'Add any accomplishments not captured in submitted daily reports.'

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get('week_start'), cleaned.get('week_end')
        if start and start.weekday() != 0:
            self.add_error('week_start', 'Choose the Monday that starts the reporting week.')
        if start and end and not cleaned.get('tasks_accomplished') and self.instance.intern_id:
            if not weekly_accomplishments(self.instance.intern, start, end):
                self.add_error('tasks_accomplished', 'Describe your accomplishments or submit an end-of-day report with completed tasks.')
        if start and end:
            if end < start:
                self.add_error('week_end', 'The period end must be on or after its start.')
            elif (end - start).days > 6:
                self.add_error('week_end', 'A weekly reporting period cannot be longer than seven days.')
        if start and self.instance.intern_id and WeeklyReport.objects.filter(intern_id=self.instance.intern_id, week_start=start).exclude(pk=self.instance.pk).exists():
            self.add_error('week_start', 'You already have a report for that reporting week.')
        return cleaned


class ReviewForm(forms.Form):
    action = forms.ChoiceField(choices=(('', 'Choose a decision'), ('revision', 'Request revision'), ('approved', 'Approve')))
    feedback = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 4, 'placeholder': 'Feedback for the intern'}))

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('action') == 'revision' and not cleaned.get('feedback', '').strip():
            self.add_error('feedback', 'Add feedback explaining what needs to be revised.')
        return cleaned


class ExportForm(forms.Form):
    report_type = forms.ChoiceField(choices=(('weekly', 'Weekly activity reports'), ('observations', 'Monitoring observations'), ('compliance', 'Submission compliance')))
    file_format = forms.ChoiceField(choices=(('pdf', 'PDF document'), ('docx', 'Word document (.docx)')), initial='pdf')
    intern = forms.ModelChoiceField(queryset=User.objects.none(), required=False, empty_label='All interns')
    start_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    end_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    include_summary = forms.BooleanField(required=False, initial=True, label='Summary statistics')
    include_details = forms.BooleanField(required=False, initial=True, label='Detailed records')
    include_charts = forms.BooleanField(required=False, initial=True, label='Charts and visualizations')
    include_feedback = forms.BooleanField(required=False, label='Administrative feedback')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['intern'].queryset = User.objects.filter(is_active=True, groups__name='Intern').distinct().order_by('last_name', 'first_name', 'username')

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('start_date') and cleaned.get('end_date') and cleaned['end_date'] < cleaned['start_date']:
            self.add_error('end_date', 'The end date must be on or after the start date.')
        if not cleaned.get('include_summary') and not cleaned.get('include_details') and not cleaned.get('include_charts'):
            self.add_error(None, 'Select at least one report section to include.')
        return cleaned
