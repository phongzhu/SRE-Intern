from uuid import uuid4

from django.conf import settings
from django.db import models
from django.utils import timezone


class Report(models.Model):
    """A daily, weekly or technical report written by an intern."""

    class Kind(models.TextChoices):
        DAILY = 'daily', 'Daily Report'
        WEEKLY = 'weekly', 'Weekly Activity Report'
        TECHNICAL = 'technical', 'Technical Report'

    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        SUBMITTED = 'submitted', 'Submitted'
        UNDER_REVIEW = 'under_review', 'Under Review'
        NEEDS_REVISION = 'needs_revision', 'Needs Revision'
        APPROVED = 'approved', 'Approved'

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='reports')
    kind = models.CharField(max_length=10, choices=Kind.choices)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.DRAFT)
    start = models.DateField()
    end = models.DateField()
    # The day of a daily report or the Monday of a weekly report. Technical reports have none.
    period = models.DateField(null=True, blank=True)
    content = models.JSONField(default=dict)
    # Unsent changes to a returned report. Reviewers keep seeing `content` until it is resubmitted.
    revision = models.JSONField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ('-updated_at', '-pk')
        constraints = [
            models.UniqueConstraint(fields=('owner', 'kind', 'period'), name='report_one_per_period'),
        ]
        indexes = [models.Index(fields=('kind', 'status', 'start'), name='report_kind_status_start')]

    def __str__(self):
        return f'{self.title} · {self.owner}'

    @property
    def title(self):
        number = self.content.get('number') or '—'
        if self.kind == self.Kind.TECHNICAL:
            return self.content.get('title') or 'Untitled report'
        if self.kind == self.Kind.WEEKLY:
            return f'Weekly Activity Report · WAR #{number}'
        return f'Daily Report · Day {number}'


class ReportEvent(models.Model):
    """One step in a report's history. Submissions keep a copy of what was sent."""

    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    role = models.CharField(max_length=10, blank=True)
    label = models.CharField(max_length=20)
    feedback = models.TextField(blank=True)
    snapshot = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ('created_at', 'pk')


def report_file_path(instance, filename):
    return f'report-files/{uuid4().hex}'


class ReportFile(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to=report_file_path)
    name = models.CharField(max_length=255)

    class Meta:
        ordering = ('pk',)
