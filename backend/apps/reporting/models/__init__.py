from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class ReviewStatus(models.TextChoices):
    PENDING = 'pending', 'Pending review'
    REVISION = 'revision', 'For revision'
    APPROVED = 'approved', 'Approved'


class ObservationCondition(models.TextChoices):
    NORMAL = 'normal', 'Normal'
    CAUTION = 'caution', 'Caution'
    CRITICAL = 'critical', 'Critical'


class Observation(models.Model):
    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='observations')
    environment = models.ForeignKey('sandbox.Environment', null=True, blank=True, on_delete=models.SET_NULL, related_name='observations')
    observed_at = models.DateTimeField(default=timezone.now)
    tool = models.CharField(max_length=120)
    service = models.CharField(max_length=180)
    cpu_percent = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)])
    memory_percent = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)])
    period_minutes = models.PositiveIntegerField(default=15, validators=[MinValueValidator(1), MaxValueValidator(10080)])
    notes = models.TextField()
    evidence = models.FileField(upload_to='reporting/evidence/%Y/%m/', blank=True, validators=[FileExtensionValidator(['png', 'jpg', 'jpeg', 'webp', 'pdf'])])
    condition = models.CharField(max_length=12, choices=ObservationCondition.choices, default=ObservationCondition.NORMAL, editable=False)
    status = models.CharField(max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)
    revision_number = models.PositiveIntegerField(default=1)
    feedback = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_observations')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-observed_at', '-pk')
        indexes = [models.Index(fields=('status', 'observed_at'), name='report_obs_status_date'), models.Index(fields=('intern', 'observed_at'), name='report_obs_intern_date')]

    def save(self, *args, **kwargs):
        peak = max(float(self.cpu_percent or 0), float(self.memory_percent or 0))
        self.condition = ObservationCondition.CRITICAL if peak >= 85 else ObservationCondition.CAUTION if peak >= 70 else ObservationCondition.NORMAL
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.service} · {self.observed_at:%Y-%m-%d}'


class ObservationRevision(models.Model):
    observation = models.ForeignKey(Observation, on_delete=models.CASCADE, related_name='revisions')
    revision_number = models.PositiveIntegerField()
    snapshot = models.JSONField()
    feedback = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=ReviewStatus.choices)
    submitted_at = models.DateTimeField()
    archived_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-revision_number',)
        constraints = [models.UniqueConstraint(fields=('observation', 'revision_number'), name='report_observation_revision_unique')]


class ObservationReview(models.Model):
    observation = models.ForeignKey(Observation, on_delete=models.CASCADE, related_name='review_events')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='observation_review_events')
    action = models.CharField(max_length=20, choices=(('revision', 'Requested revision'), ('approved', 'Approved')))
    feedback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)


class WeeklyReport(models.Model):
    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='weekly_reports')
    week_start = models.DateField()
    week_end = models.DateField()
    tasks_accomplished = models.TextField()
    technical_findings = models.TextField()
    skills_gained = models.TextField()
    challenges = models.TextField(blank=True)
    next_steps = models.TextField()
    status = models.CharField(max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)
    revision_number = models.PositiveIntegerField(default=1)
    feedback = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_weekly_reports')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-week_start', '-submitted_at')
        constraints = [models.UniqueConstraint(fields=('intern', 'week_start'), name='report_intern_week_unique')]
        indexes = [models.Index(fields=('status', 'week_start'), name='report_week_status'), models.Index(fields=('intern', 'week_start'), name='report_week_intern')]

    def __str__(self):
        return f'{self.intern} · week of {self.week_start}'


class WeeklyReportRevision(models.Model):
    report = models.ForeignKey(WeeklyReport, on_delete=models.CASCADE, related_name='revisions')
    revision_number = models.PositiveIntegerField()
    snapshot = models.JSONField()
    feedback = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=ReviewStatus.choices)
    submitted_at = models.DateTimeField()
    archived_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-revision_number',)
        constraints = [models.UniqueConstraint(fields=('report', 'revision_number'), name='report_weekly_revision_unique')]


class WeeklyReportReview(models.Model):
    report = models.ForeignKey(WeeklyReport, on_delete=models.CASCADE, related_name='review_events')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='weekly_report_review_events')
    action = models.CharField(max_length=20, choices=(('revision', 'Requested revision'), ('approved', 'Approved')))
    feedback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

from .daily import DailyReport  # noqa: F401
from .report import Report, ReportEvent, ReportFile  # noqa: F401
