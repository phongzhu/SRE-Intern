from django import forms

from apps.sandbox.models import Environment
from ..models import Observation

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


class ReviewForm(forms.Form):
    action = forms.ChoiceField(choices=(('', 'Choose a decision'), ('revision', 'Request revision'), ('approved', 'Approve')))
    feedback = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 4, 'placeholder': 'Feedback for the intern'}))

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('action') == 'revision' and not cleaned.get('feedback', '').strip():
            self.add_error('feedback', 'Add feedback explaining what needs to be revised.')
        return cleaned
