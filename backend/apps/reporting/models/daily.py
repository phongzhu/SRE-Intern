from django.conf import settings
from django.db import models


class DailyReport(models.Model):
    class Kind(models.TextChoices):
        SOD = 'sod', 'Start of day'
        EOD = 'eod', 'End of day'

    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='daily_reports')
    date = models.DateField()
    kind = models.CharField(max_length=3, choices=Kind.choices)
    availability = models.CharField(max_length=50)
    task_snapshot = models.JSONField(default=list)
    notes = models.TextField(blank=True)
    issues = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-date', '-submitted_at')
        constraints = [
            models.UniqueConstraint(fields=('intern', 'date', 'kind'), name='report_unique_daily_kind'),
        ]
