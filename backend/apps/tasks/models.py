from uuid import uuid4

from django.conf import settings
from django.db import models


class TaskType(models.Model):
    name = models.CharField(max_length=60)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(models.functions.Lower('name'), name='unique_task_type_name'),
        ]


class Task(models.Model):
    class Priority(models.TextChoices):
        LOW = 'low', 'Low'
        NORMAL = 'normal', 'Normal'
        HIGH = 'high', 'High'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        IN_PROGRESS = 'in_progress', 'In progress'
        COMPLETED = 'completed', 'Completed'

    assignment_group = models.UUIDField(default=uuid4, editable=False)
    assigned = models.BooleanField(default=True)
    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='tasks')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='created_tasks')
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=60, blank=True, default='')
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    work_date = models.DateField()
    start_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    subtasks = models.JSONField(default=list, blank=True)
    due_date = models.DateField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-work_date', '-pk')
        constraints = [models.UniqueConstraint(fields=('assignment_group', 'intern'), name='unique_intern_per_task_group')]
        indexes = [models.Index(fields=('intern', 'status', 'work_date'))]

    @classmethod
    def kind_choices(cls):
        return [(name, name) for name in TaskType.objects.values_list('name', flat=True)]

    def get_kind_display(self):
        return self.kind or '—'

    def save(self, *args, **kwargs):
        if self.start_date is None:
            self.start_date = self.work_date
        super().save(*args, **kwargs)

    @property
    def finished_subtasks(self):
        return sum(item['done'] for item in self.subtasks)

    @property
    def source_label(self):
        if self.created_by_id and self.created_by_id == self.intern_id:
            return 'Self-recorded'
        return 'Assigned'


class TaskActivity(models.Model):
    class Kind(models.TextChoices):
        CREATED = 'created', 'Created'
        EDITED = 'edited', 'Edited'
        PROGRESS = 'progress', 'Progress update'
        COMMENT = 'feedback', 'Comment'

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='activity')
    parent = models.ForeignKey('self', null=True, blank=True, related_name='replies', on_delete=models.SET_NULL)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    status = models.CharField(max_length=15, choices=Task.Status.choices, blank=True)
    remarks = models.TextField(blank=True)
    issues = models.TextField(blank=True)
    completion_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-pk')


def attachment_path(instance, filename):
    return f'task-attachments/{uuid4().hex}'


class TaskAttachment(models.Model):
    activity = models.ForeignKey(TaskActivity, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to=attachment_path)
    filename = models.CharField(max_length=255)
