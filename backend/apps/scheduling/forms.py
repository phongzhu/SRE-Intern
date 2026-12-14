from django import forms
from django.utils import timezone

from .models import Availability, AvailabilityRequest, Rotation, RotationDay, ScheduleGroup, ScheduleOverride


class RequestForm(forms.ModelForm):
    class Meta:
        model = AvailabilityRequest
        fields = ('date', 'kind', 'reason')
        widgets = {'date': forms.DateInput(attrs={'type': 'date'}), 'reason': forms.Textarea(attrs={'rows': 3})}

    def clean_date(self):
        value = self.cleaned_data['date']
        if value < timezone.localdate():
            raise forms.ValidationError('Choose today or a future date.')
        return value


class DecisionForm(forms.Form):
    status = forms.ChoiceField(choices=[
        (AvailabilityRequest.Status.APPROVED, 'Approve'),
        (AvailabilityRequest.Status.REJECTED, 'Reject'),
    ])
    remarks = forms.CharField(required=False, max_length=1000, widget=forms.Textarea(attrs={'rows': 2}))


class RotationConfigurationForm(forms.ModelForm):
    interns = forms.ModelMultipleChoiceField(queryset=None, required=False, label='Individual interns')
    group = forms.ModelChoiceField(queryset=None, required=False, label='Schedule group')
    exclusions = forms.CharField(required=False, label='Holidays and excluded dates',
                                help_text='Enter dates as YYYY-MM-DD, separated by commas or new lines.',
                                widget=forms.Textarea(attrs={'rows': 2}))

    class Meta:
        model = Rotation
        fields = ('name', 'starts_on', 'ends_on', 'weeks')
        widgets = {
            'starts_on': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'ends_on': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
        }
        labels = {'starts_on': 'Effective start date (Monday)', 'ends_on': 'Effective end date',
                  'weeks': 'Weeks in repeating cycle'}

    def __init__(self, *args, interns, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['interns'].queryset = interns
        self.fields['interns'].label_from_instance = lambda user: user.get_full_name() or user.username
        self.fields['group'].queryset = ScheduleGroup.objects.all()

    def clean_exclusions(self):
        from datetime import date

        try:
            entries = set(date.fromisoformat(value) for value in self.cleaned_data['exclusions'].replace(',', ' ').split())
        except ValueError:
            raise forms.ValidationError('Enter dates in YYYY-MM-DD format.')
        return sorted(entries)

    def clean(self):
        data = super().clean()
        start, end = data.get('starts_on'), data.get('ends_on')
        if start and (start.weekday() or start.year > 9998):
            self.add_error('starts_on', 'Choose a Monday to begin the cycle.')
        if start and end and end < start:
            self.add_error('ends_on', 'Choose a date on or after the start.')
        for date in data.get('exclusions', []):
            if (start and date < start) or (end and date > end):
                self.add_error('exclusions', 'Excluded dates must be within the rotation dates.')
                break
        return data


class PatternForm(forms.Form):
    week = forms.IntegerField(min_value=1, max_value=12)
    weekday = forms.TypedChoiceField(choices=RotationDay._meta.get_field('weekday').choices, coerce=int)
    availability = forms.ChoiceField(required=False, choices=[('', 'Unconfigured'), *[choice for choice in Availability.choices if choice[0] != Availability.HOLIDAY]])
    starts_at = forms.TimeField(required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    split_at = forms.TimeField(required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    ends_at = forms.TimeField(required=False, widget=forms.TimeInput(attrs={'type': 'time'}))

    def clean(self):
        data = super().clean()
        start, end, split = data.get('starts_at'), data.get('ends_at'), data.get('split_at')
        if (start or end or split) and (not start or not end or start >= end or (split and not start < split < end)):
            raise forms.ValidationError('Enter a start and end in order. The optional split time must fall between them.')
        if not data.get('availability') and (start or end or split):
            raise forms.ValidationError('Select an availability before entering hours.')
        if data.get('availability') == Availability.OFF and (start or end or split):
            raise forms.ValidationError('Rest days do not have working hours.')
        if split and data.get('availability') != Availability.FULL:
            raise forms.ValidationError('A split time is only used for full days.')
        return data


class DateAdjustmentForm(forms.ModelForm):
    reason = forms.CharField(max_length=500, widget=forms.Textarea(attrs={'rows': 2}))

    class Meta:
        model = ScheduleOverride
        fields = ('availability', 'reason')


class ScheduleGroupForm(forms.ModelForm):
    class Meta:
        model = ScheduleGroup
        fields = ('name', 'interns')

    def __init__(self, *args, interns, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['interns'].queryset = interns
        self.fields['interns'].label_from_instance = lambda user: user.get_full_name() or user.username
