from pathlib import Path
from uuid import uuid4

from django.contrib.auth.models import AbstractUser
from django.core.validators import FileExtensionValidator
from django.db import models


def avatar_upload_to(instance, filename):
    extension = Path(filename).suffix.lower()
    return f'avatars/{instance.pk or "new"}/{uuid4().hex}{extension}'


COLOR_SCHEMES = (
    ('brand', 'Official brand palette'),
)
FONT_CHOICES = (
    ('system', 'System default'),
    ('arial', 'Arial'),
    ('verdana', 'Verdana'),
    ('trebuchet', 'Trebuchet MS'),
    ('georgia', 'Georgia'),
)
FONT_SIZE_CHOICES = (
    ('small', 'Small'),
    ('medium', 'Medium'),
    ('large', 'Large'),
)

class User(AbstractUser):
    middle_name = models.CharField(max_length=150, blank=True)
    suffix = models.CharField(max_length=20, blank=True)
    email = models.EmailField(unique=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    avatar = models.ImageField(
        upload_to=avatar_upload_to,
        blank=True,
        validators=[FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'webp'])],
    )
    color_scheme = models.CharField(max_length=16, choices=COLOR_SCHEMES, default='brand')
    font_size = models.CharField(max_length=8, choices=FONT_SIZE_CHOICES, default='medium')
    heading_font = models.CharField(max_length=16, choices=FONT_CHOICES, default='system')
    body_font = models.CharField(max_length=16, choices=FONT_CHOICES, default='system')
    REQUIRED_FIELDS = ['email', 'first_name', 'last_name']

    def get_full_name(self):
        return ' '.join(filter(None, [self.first_name, self.middle_name, self.last_name, self.suffix]))
