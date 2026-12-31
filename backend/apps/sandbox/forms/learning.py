from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, URLValidator

from ..models import LearningModule, TrainingLink

LISTS = ('outline', 'objectives', 'prerequisites', 'concepts', 'commands', 'checklist', 'resources')
MAX_ITEMS = 50
MAX_ITEM_LENGTH = 500
valid_url = URLValidator(schemes=['http', 'https'], message='Use an HTTP or HTTPS address.')


class ModuleForm(forms.ModelForm):
    order = forms.IntegerField(min_value=1)

    class Meta:
        model = LearningModule
        fields = ('code', 'title', 'level', 'status', 'description', 'overview', 'notes', 'knowledge', 'tools', 'outcomes')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].validators.append(RegexValidator(r'^[A-Za-z0-9_-]+\Z', 'Use letters, numbers, hyphens or underscores.'))

    def clean_code(self):
        code = self.cleaned_data['code'].upper()
        if LearningModule.objects.filter(code=code).exclude(pk=self.instance.pk).exists():
            raise ValidationError('Choose a unique code.')
        return code

    def clean(self):
        cleaned = super().clean()
        for name in LISTS:
            values = [value.strip() for value in self.data.getlist(name) if value.strip()]
            if len(values) > MAX_ITEMS or any(len(value) > MAX_ITEM_LENGTH for value in values):
                raise ValidationError(f'Keep {name} within {MAX_ITEMS} items of {MAX_ITEM_LENGTH} characters each.')
            cleaned[name] = values
        for url in cleaned['resources']:
            valid_url(url)
        # Progress is stored by step text, so two equal steps could not be told apart.
        if len(set(cleaned['outline'])) != len(cleaned['outline']):
            raise ValidationError('Each outline step must be different.')
        if cleaned.get('status') == LearningModule.Status.PUBLISHED and not cleaned['outline']:
            raise ValidationError('Add a course outline step before publishing.')
        return cleaned

    def _post_clean(self):
        super()._post_clean()
        for name in LISTS:
            if name in self.cleaned_data:
                setattr(self.instance, name, self.cleaned_data[name])


class LinkForm(forms.ModelForm):
    class Meta:
        model = TrainingLink
        fields = ('name', 'url', 'description', 'instructions')

    def clean_url(self):
        valid_url(self.cleaned_data['url'])
        return self.cleaned_data['url']
