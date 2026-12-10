from django import forms

from ..models import AuditEvent


class AuditFilters(forms.Form):
    q = forms.CharField(
        label='Search activities', required=False, max_length=150,
        widget=forms.TextInput(attrs={'type': 'search', 'placeholder': 'Search user or activity'}),
    )
    module = forms.ChoiceField(choices=[('', 'All modules'), *AuditEvent.Module.choices], required=False)
    action = forms.ChoiceField(choices=[('', 'All actions'), *AuditEvent.Action.choices], required=False)
    actor_role = forms.ChoiceField(label='Role', choices=[('', 'All roles'), *AuditEvent.Role.choices], required=False)
    start = forms.DateField(label='From', required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    end = forms.DateField(label='To', required=False, widget=forms.DateInput(attrs={'type': 'date'}))

    def clean(self):
        data = super().clean()
        if data.get('start') and data.get('end') and data['start'] > data['end']:
            self.add_error('end', 'Choose an end date on or after the start date.')
        return data
