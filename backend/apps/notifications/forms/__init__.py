from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from ..models import Notification
from ..services.notifications import active_interns


class ComposeForm(forms.Form):
    kind = forms.ChoiceField(choices=[
        (Notification.Kind.ANNOUNCEMENT, 'Announcement'),
        (Notification.Kind.DIRECT, 'Direct notification'),
    ])
    all_interns = forms.BooleanField(required=False, label='All active interns')
    recipients = forms.ModelMultipleChoiceField(
        queryset=get_user_model().objects.none(), required=False,
    )
    title = forms.CharField(max_length=160)
    message = forms.CharField(max_length=5000, widget=forms.Textarea(attrs={'rows': 5}))
    email = forms.BooleanField(required=False, label='Also send through email')
    pinned = forms.BooleanField(required=False, label='Pin announcement')
    expires_at = forms.DateTimeField(required=False, label='Announcement expiry',
                                     widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.interns = active_interns().order_by('first_name', 'last_name', 'username')
        self.fields['recipients'].queryset = self.interns
        self.fields['recipients'].label_from_instance = lambda user: user.get_full_name() or user.username

    def clean(self):
        data = super().clean()
        if data.get('all_interns'):
            data['recipients'] = self.interns
        if not data.get('recipients'):
            self.add_error('recipients', 'Select at least one active intern.')
        if data.get('expires_at') and data['expires_at'] <= timezone.now():
            self.add_error('expires_at', 'Choose a future expiry time or clear this field.')
        return data
