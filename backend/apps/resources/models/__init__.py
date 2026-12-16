from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.validators import FileExtensionValidator, URLValidator
from django.db import models
from django.db.models import Q


DOCUMENT_EXTENSIONS = ('pdf', 'docx', 'xlsx', 'pptx', 'txt', 'md', 'csv', 'png', 'jpg', 'jpeg', 'webp')
MAX_DOCUMENT_SIZE = 9 * 1024 * 1024


def resource_document_path(instance, filename):
    return f'resources/{uuid4().hex}/{Path(filename).name}'


class ResourceType(models.Model):
    class ContentKind(models.TextChoices):
        GUIDE = 'guide', 'Text instructions'
        DOCUMENT = 'document', 'Uploaded file'
        LINK = 'link', 'Web address'

    name = models.CharField(max_length=60, unique=True)
    content_kind = models.CharField(max_length=12, choices=ContentKind.choices)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class Resource(models.Model):
    class Kind(models.TextChoices):
        GUIDE = 'guide', 'Guide'
        DOCUMENT = 'document', 'Document'
        LINK = 'link', 'Link'

    mentor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="mentored_resources")
    class Audience(models.TextChoices):
        ALL = 'all', 'All assigned interns'
        SELECTED = 'selected', 'Selected interns'

    audience = models.CharField(max_length=8, choices=Audience.choices, default=Audience.ALL)
    selected_interns = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='selected_resources')
    title = models.CharField(max_length=180)
    description = models.CharField(max_length=300, blank=True)
    resource_type = models.CharField(max_length=60, default='')
    kind = models.CharField(max_length=12, choices=Kind.choices)
    guide = models.TextField(blank=True)
    document = models.FileField(
        upload_to=resource_document_path,
        max_length=255,
        blank=True,
        validators=[FileExtensionValidator(DOCUMENT_EXTENSIONS)],
    )
    link = models.URLField(max_length=500, blank=True, validators=[URLValidator(schemes=['http', 'https'])])
    is_published = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-updated_at', '-pk')
        constraints = [
            models.CheckConstraint(
                condition=(
                    (Q(kind='guide', document='', link='') & ~Q(guide=''))
                    | (Q(kind='document', guide='', link='') & ~Q(document=''))
                    | (Q(kind='link', guide='', document='') & ~Q(link=''))
                ),
                name='resource_has_matching_content',
            ),
        ]

    @property
    def document_name(self):
        return Path(self.document.name).name if self.document else ''

    def save(self, *args, **kwargs):
        if not self.resource_type.strip() and self.kind:
            self.resource_type = self.get_kind_display()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
