from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone


class Environment(models.Model):
    class Kind(models.TextChoices):
        DOCKER = 'docker', 'Docker'
        VM = 'vm', 'Virtual machine'
        OTHER = 'other', 'Other'

    class Status(models.TextChoices):
        AVAILABLE = 'available', 'Available'
        MAINTENANCE = 'maintenance', 'Maintenance'
        OFFLINE = 'offline', 'Offline'

    name = models.CharField(max_length=140, unique=True)
    description = models.CharField(max_length=300, blank=True)
    environment_type = models.CharField(max_length=12, choices=Kind.choices, default=Kind.DOCKER)
    hostname = models.CharField(max_length=180, blank=True)
    operating_system = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AVAILABLE)
    access_requirements = models.CharField(max_length=240, blank=True)
    access_instructions = models.TextField(blank=True)
    administrative_notes = models.TextField(blank=True)
    last_verified = models.DateField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='verified_sandbox_environments')
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='created_sandbox_environments')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class ServiceEndpoint(models.Model):
    class Status(models.TextChoices):
        RUNNING = 'running', 'Running'
        STOPPED = 'stopped', 'Stopped'
        UNKNOWN = 'unknown', 'Unknown'

    environment = models.ForeignKey(Environment, on_delete=models.CASCADE, related_name='endpoints')
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=240, blank=True)
    address = models.URLField(max_length=500, blank=True)
    port = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(65535)])
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.UNKNOWN)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('name',)
        constraints = [models.UniqueConstraint(fields=('environment', 'name'), name='sandbox_endpoint_name_unique')]

    def __str__(self):
        return f'{self.name} ({self.environment})'


class Assignment(models.Model):
    environment = models.ForeignKey(Environment, on_delete=models.PROTECT, related_name='assignments')
    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='sandbox_assignments')
    start_date = models.DateField(default=timezone.localdate)
    end_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='created_sandbox_assignments')
    ended_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='ended_sandbox_assignments')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-start_date', '-created_at')
        constraints = [models.UniqueConstraint(fields=('environment', 'intern'), condition=models.Q(end_date__isnull=True), name='sandbox_one_active_assignment')]

    @property
    def is_active(self):
        return self.end_date is None or self.end_date >= timezone.localdate()


class Exercise(models.Model):
    class Level(models.TextChoices):
        BEGINNER = 'beginner', 'Beginner'
        INTERMEDIATE = 'intermediate', 'Intermediate'
        ADVANCED = 'advanced', 'Advanced'

    title = models.CharField(max_length=180)
    category = models.CharField(max_length=80)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER)
    objective = models.TextField()
    prerequisites = models.TextField(blank=True)
    instructions = models.TextField()
    expected_output = models.TextField(blank=True)
    environments = models.ManyToManyField(Environment, blank=True, related_name='exercises')
    resource = models.ForeignKey('resources.Resource', null=True, blank=True, on_delete=models.SET_NULL, related_name='sandbox_exercises')
    is_published = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='created_sandbox_exercises')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('category', 'title')

    def __str__(self):
        return self.title


class EnvironmentStatusHistory(models.Model):
    environment = models.ForeignKey(Environment, on_delete=models.CASCADE, related_name='status_history')
    old_status = models.CharField(max_length=16, choices=Environment.Status.choices)
    new_status = models.CharField(max_length=16, choices=Environment.Status.choices)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)


class SandboxActivity(models.Model):
    environment = models.ForeignKey(Environment, null=True, blank=True, on_delete=models.SET_NULL, related_name='activity')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    description = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return self.description


from .learning import LearningModule, ModuleProgress, TrainingLink  # noqa: E402,F401
