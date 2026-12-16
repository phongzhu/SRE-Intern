from uuid import uuid4

from django.conf import settings
from django.db import models


class Task(models.Model):
    class Kind(models.TextChoices):
        REGULAR = 'regular', 'Regular'
        AD_HOC = 'ad_hoc', 'Ad hoc'

    class Priority(models.TextChoices):
        LOW = 'low', 'Low'
        NORMAL = 'normal', 'Normal'
        HIGH = 'high', 'High'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        IN_PROGRESS = 'in_progress', 'In progress'
        COMPLETED = 'completed', 'Completed'

    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='tasks')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='created_tasks')
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.REGULAR)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    work_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-work_date', '-pk')
        indexes = [models.Index(fields=('intern', 'status', 'work_date'))]

    @property
    def source_label(self):
        if self.kind == self.Kind.AD_HOC and self.created_by_id == self.intern_id:
            return 'Self-recorded'
        return 'Assigned'


class TaskActivity(models.Model):
    class Kind(models.TextChoices):
        CREATED = 'created', 'Created'
        EDITED = 'edited', 'Edited'
        PROGRESS = 'progress', 'Progress update'
        FEEDBACK = 'feedback', 'Feedback'

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='activity')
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
