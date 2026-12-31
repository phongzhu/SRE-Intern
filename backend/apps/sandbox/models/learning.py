from django.conf import settings
from django.db import models
from django.utils import timezone


class LearningModule(models.Model):
    """One guide in the Sandbox curriculum. Exercises themselves live on the external platform."""

    class Level(models.TextChoices):
        BEGINNER = 'beginner', 'Beginner'
        INTERMEDIATE = 'intermediate', 'Intermediate'
        ADVANCED = 'advanced', 'Advanced'

    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'
        ARCHIVED = 'archived', 'Archived'

    code = models.CharField(max_length=16, unique=True)
    title = models.CharField(max_length=140)
    level = models.CharField(max_length=12, choices=Level.choices, default=Level.BEGINNER)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    # Order within the level.
    position = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    overview = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    knowledge = models.TextField(blank=True)
    tools = models.TextField(blank=True)
    outcomes = models.TextField(blank=True)
    # Lists of short strings.
    outline = models.JSONField(default=list, blank=True)
    objectives = models.JSONField(default=list, blank=True)
    prerequisites = models.JSONField(default=list, blank=True)
    concepts = models.JSONField(default=list, blank=True)
    commands = models.JSONField(default=list, blank=True)
    checklist = models.JSONField(default=list, blank=True)
    resources = models.JSONField(default=list, blank=True)
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ('position', 'pk')

    def __str__(self):
        return f'{self.code} · {self.title}'


class TrainingLink(models.Model):
    """An external platform listed under Sandbox Access."""

    name = models.CharField(max_length=140)
    url = models.CharField(max_length=500)
    description = models.TextField()
    instructions = models.TextField()
    is_sandbox = models.BooleanField(default=False)

    class Meta:
        ordering = ('pk',)

    def __str__(self):
        return self.name


class ModuleProgress(models.Model):
    """The outline steps an intern has ticked. Steps are kept as text so they survive reordering."""

    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='module_progress')
    module = models.ForeignKey(LearningModule, on_delete=models.CASCADE, related_name='progress')
    steps = models.JSONField(default=list)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('intern', 'module'), name='sandbox_one_progress_per_module')]
