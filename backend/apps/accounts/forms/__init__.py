from pathlib import Path

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group
from django.db.models import Q

from apps.accounts.models import User
from apps.accounts.roles import ADMIN, INTERN, MENTOR, PORTAL_ROLES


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


class ManagedAccountFields:
    def __init__(self, *args, can_manage_roles=False, **kwargs):
        super().__init__(*args, **kwargs)
        existing = self.instance.pk is not None
        protected = existing and (
            self.instance.is_superuser or self.instance.groups.filter(name=ADMIN).exists()
        )
        available_roles = PORTAL_ROLES if can_manage_roles else (INTERN, MENTOR)
        self.assignable_groups = Group.objects.filter(name__in=available_roles).order_by('name')
        if protected and not can_manage_roles:
            self.fields.pop('groups')
        else:
            self.fields['groups'].queryset = self.assignable_groups
            if existing:
                current_roles = {group.name: group.pk for group in self.instance.groups.filter(pk__in=self.assignable_groups)}
                self.initial.setdefault('groups', next((current_roles[role] for role in PORTAL_ROLES if role in current_roles), None))
        self.intern_role_id = self.assignable_groups.filter(name=INTERN).values_list('pk', flat=True).first()

        current_mentor = self.instance.mentor_id
        self.fields['mentor'].queryset = User.objects.filter(
            Q(is_active=True, groups__name=MENTOR) | Q(pk=current_mentor),
        ).exclude(pk=self.instance.pk).distinct().order_by('first_name', 'last_name', 'username')
        self.fields['mentor'].label_from_instance = lambda user: (
            user.get_full_name() or user.username
        ) + ('' if user.is_active else ' (inactive)')
        self.fields['mentor'].help_text = 'Optional. Select a mentor for an intern account.'

    def clean(self):
        data = super().clean()
        role = data.get('groups')
        if not role or role.name != INTERN:
            data['mentor'] = None
        if role and role.name != MENTOR and self.instance.pk and self.instance.mentees.exists():
            self.add_error(None, 'Reassign or clear this mentor’s intern assignments before changing their role.')
        return data

    def save(self, commit=True):
        user = super().save(commit=commit)
        if 'groups' not in self.cleaned_data:
            return user

        def save_groups():
            selected = self.cleaned_data['groups']
            other_groups = user.groups.exclude(pk__in=self.assignable_groups)
            user.groups.set([*other_groups, selected])

        if commit:
            save_groups()
        else:
            save_related = self.save_m2m

            def save_m2m():
                save_related()
                save_groups()

            self.save_m2m = save_m2m
        return user


def portal_roles_field():
    return forms.ModelChoiceField(
        queryset=Group.objects.none(),
        label='Portal role',
        empty_label='Select a role',
    )


class ManagedUserForm(ManagedAccountFields, forms.ModelForm):
    groups = portal_roles_field()

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'middle_name', 'last_name', 'suffix', 'mentor', 'is_active')
        labels = {'email': 'Email address', 'is_active': 'Account status'}
        widgets = {'is_active': forms.CheckboxInput(attrs={
            'role': 'switch', 'aria-label': 'Account status', 'aria-describedby': 'account-status-help',
        })}


class ManagedUserCreateForm(ManagedAccountFields, UserCreationForm):
    groups = portal_roles_field()

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email', 'first_name', 'middle_name', 'last_name', 'suffix', 'mentor')
        widgets = {'username': forms.TextInput(attrs={'autocomplete': 'off'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.pop('autofocus', None)
