from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.resources.models import Resource
from ..models import Assignment, Environment, Exercise, ServiceEndpoint

User = get_user_model()


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = 'sandbox-check' if isinstance(field.widget, forms.CheckboxInput) else 'sandbox-control'
            field.widget.attrs['class'] = f'{field.widget.attrs.get("class", "")} {css}'.strip()


class EnvironmentForm(StyledModelForm):
    class Meta:
        model = Environment
        fields = ('name', 'description', 'environment_type', 'hostname', 'operating_system', 'status', 'access_requirements', 'access_instructions', 'administrative_notes', 'last_verified')
        widgets = {'access_instructions': forms.Textarea(attrs={'rows': 3}), 'administrative_notes': forms.Textarea(attrs={'rows': 3}), 'last_verified': forms.DateInput(attrs={'type': 'date'})}


class EndpointForm(StyledModelForm):
    class Meta:
        model = ServiceEndpoint
        fields = ('name', 'description', 'address', 'port', 'status')


class AssignmentForm(StyledModelForm):
    notify_intern = forms.BooleanField(required=False, initial=True, label='Notify intern about this assignment')

    class Meta:
        model = Assignment
        fields = ('intern', 'environment', 'start_date', 'notes')
        widgets = {'start_date': forms.DateInput(attrs={'type': 'date'}), 'notes': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['intern'].queryset = User.objects.filter(is_active=True, groups__name='Intern').distinct().order_by('last_name', 'first_name')
        self.fields['environment'].queryset = Environment.objects.filter(is_archived=False, status=Environment.Status.AVAILABLE).order_by('name')
        self.fields['start_date'].initial = timezone.localdate

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('intern') and cleaned.get('environment') and Assignment.objects.filter(intern=cleaned['intern'], environment=cleaned['environment'], end_date__isnull=True).exists():
            raise forms.ValidationError('This intern already has an active assignment to this environment.')
        return cleaned


class ExerciseForm(StyledModelForm):
    class Meta:
        model = Exercise
        fields = ('title', 'category', 'level', 'objective', 'prerequisites', 'instructions', 'expected_output', 'environments', 'resource', 'is_published')
        widgets = {'objective': forms.Textarea(attrs={'rows': 3}), 'prerequisites': forms.Textarea(attrs={'rows': 2}), 'instructions': forms.Textarea(attrs={'rows': 7}), 'expected_output': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['environments'].queryset = Environment.objects.filter(is_archived=False).order_by('name')
        self.fields['resource'].queryset = Resource.objects.filter(is_published=True).order_by('title')
        self.fields['resource'].required = False


class StatusForm(forms.Form):
    status = forms.ChoiceField(choices=Environment.Status.choices)
    note = forms.CharField(required=False, max_length=300, widget=forms.TextInput(attrs={'placeholder': 'Optional status update note'}))
