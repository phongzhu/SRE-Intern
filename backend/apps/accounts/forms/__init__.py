from pathlib import Path

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group

from apps.accounts.models import User


class ProfileSettingsForm(forms.ModelForm):
    remove_avatar = forms.BooleanField(required=False, label='Remove current profile picture')
    remove_company_logo = forms.BooleanField(required=False, label='Use the default company logo')

    class Meta:
        model = User
        fields = (
            'first_name', 'middle_name', 'last_name', 'suffix', 'avatar', 'company_logo', 'website_name', 'website_tagline',
            'primary_color', 'secondary_color', 'background_color', 'theme_mode', 'font_size', 'heading_font', 'body_font',
        )
        labels = {
            'first_name': 'First name',
            'middle_name': 'Middle name',
            'last_name': 'Last name',
            'suffix': 'Suffix',
            'avatar': 'Profile picture',
            'company_logo': 'Company logo',
            'website_name': 'Website name',
            'website_tagline': 'Tagline',
            'primary_color': 'Primary color',
            'secondary_color': 'Secondary color',
            'background_color': 'Page background',
            'theme_mode': 'Color mode',
            'font_size': 'Text size',
            'heading_font': 'Header font',
            'body_font': 'Body font',
        }
        help_texts = {
            'avatar': 'JPG, PNG, or WebP. Maximum file size: 2 MB.',
            'company_logo': 'JPG, PNG, or WebP. Maximum file size: 2 MB.',
        }
        widgets = {
            'first_name': forms.TextInput(attrs={'autocomplete': 'given-name'}),
            'middle_name': forms.TextInput(attrs={'autocomplete': 'additional-name'}),
            'last_name': forms.TextInput(attrs={'autocomplete': 'family-name'}),
            'suffix': forms.TextInput(attrs={'autocomplete': 'honorific-suffix'}),
            'avatar': forms.FileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
            'company_logo': forms.FileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
            'primary_color': forms.HiddenInput(),
            'secondary_color': forms.HiddenInput(),
            'background_color': forms.HiddenInput(),
        }

    def __init__(self, *args, can_manage_branding=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not can_manage_branding:
            for field_name in ('company_logo', 'website_name', 'website_tagline', 'remove_company_logo'):
                self.fields.pop(field_name, None)

    def clean_avatar(self):
        return self._clean_image('avatar')

    def clean_company_logo(self):
        return self._clean_image('company_logo')

    def _clean_image(self, field_name):
        image = self.cleaned_data.get(field_name)
        uploaded = self.files.get(self.add_prefix(field_name))
        if image and uploaded:
            if image.size > 2 * 1024 * 1024:
                raise forms.ValidationError('Choose an image smaller than 2 MB.')
            image_format = getattr(getattr(image, 'image', None), 'format', None)
            extension = Path(image.name).suffix.lower()
            valid_formats = {
                '.jpg': 'JPEG', '.jpeg': 'JPEG', '.png': 'PNG', '.webp': 'WEBP',
            }
            if valid_formats.get(extension) != image_format:
                raise forms.ValidationError('The file extension must match the image format.')
            dimensions = getattr(getattr(image, 'image', None), 'size', (0, 0))
            if max(dimensions) > 4096:
                raise forms.ValidationError('Choose an image no larger than 4096 pixels in either dimension.')
        return image


class ManagedUserForm(forms.ModelForm):
    groups = forms.ModelMultipleChoiceField(
        queryset=Group.objects.order_by('name'),
        required=False,
        label='Portal roles',
        help_text='Choose Admin or Intern. Roles control access to portal administration features.',
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'middle_name', 'last_name', 'suffix', 'is_active')
        labels = {
            'username': 'Username',
            'email': 'Email address',
            'first_name': 'First name',
            'middle_name': 'Middle name',
            'last_name': 'Last name',
            'suffix': 'Suffix',
            'is_active': 'Account is active',
        }

    def __init__(self, *args, can_manage_roles=False, **kwargs):
        super().__init__(*args, **kwargs)
        if can_manage_roles:
            self.fields['groups'].queryset = Group.objects.filter(name__in=('Admin', 'Intern')).order_by('name')
        else:
            self.fields.pop('groups')

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            user.groups.set(self.cleaned_data.get('groups', user.groups.all()))
        else:
            self.save_m2m = lambda: user.groups.set(self.cleaned_data.get('groups', user.groups.all()))
        return user


class ManagedUserCreateForm(UserCreationForm):
    groups = forms.ModelMultipleChoiceField(
        queryset=Group.objects.order_by('name'),
        required=False,
        label='Portal roles',
        help_text='Choose Admin or Intern. Roles control access to portal administration features.',
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email', 'first_name', 'middle_name', 'last_name', 'suffix')

    def __init__(self, *args, can_manage_roles=False, **kwargs):
        super().__init__(*args, **kwargs)
        if can_manage_roles:
            self.fields['groups'].queryset = Group.objects.filter(name__in=('Admin', 'Intern')).order_by('name')
        else:
            self.fields.pop('groups')

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            user.groups.set(self.cleaned_data.get('groups', Group.objects.filter(name='Intern')))
        else:
            self.save_m2m = lambda: user.groups.set(self.cleaned_data.get('groups', Group.objects.filter(name='Intern')))
        return user
