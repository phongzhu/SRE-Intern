from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Availability(models.TextChoices):
    FULL = 'full', 'Scheduled'
    OFF = 'off', 'Not scheduled'
    MORNING = 'morning', 'Half-day (morning shift)'
    AFTERNOON = 'afternoon', 'Half-day (afternoon shift)'
    HOLIDAY = 'holiday', 'Holiday'


class ScheduleGroup(models.Model):
    name = models.CharField(max_length=100, unique=True)
    interns = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='schedule_groups', blank=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class Rotation(models.Model):
    name = models.CharField(max_length=100)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    archived_on = models.DateField(null=True, blank=True)
    previous_version = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT)
    weeks = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(12)])

    @property
    def repetition_stop_date(self):
        """Last day of the current or first cycle, if later cycles remain."""
        if self.archived_on:
            return None
        cycle_days = self.weeks * 7
        elapsed = max(0, (timezone.localdate() - self.starts_on).days)
        last_day = self.starts_on + timedelta(days=(elapsed // cycle_days + 1) * cycle_days - 1)
        return last_day if not self.ends_on or self.ends_on > last_day else None

    def __str__(self):
        return self.name


class RotationDay(models.Model):
    rotation = models.ForeignKey(Rotation, on_delete=models.CASCADE, related_name='days')
    week = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    weekday = models.PositiveSmallIntegerField(choices=list(enumerate(('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'))))
    availability = models.CharField(max_length=12, choices=Availability.choices)
    starts_at = models.TimeField(null=True, blank=True)
    split_at = models.TimeField(null=True, blank=True)
    ends_at = models.TimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('rotation', 'week', 'weekday'), name='schedule_unique_rotation_day')]


class RotationHoliday(models.Model):
    rotation = models.ForeignKey(Rotation, on_delete=models.CASCADE, related_name='holidays')
    date = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=('rotation', 'date'), name='schedule_unique_rotation_holiday')]


class RotationAssignment(models.Model):
    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='schedule_rotations')
    rotation = models.ForeignKey(Rotation, on_delete=models.PROTECT)
    effective_on = models.DateField()
    group = models.ForeignKey(ScheduleGroup, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('intern', 'effective_on'), name='schedule_unique_assignment_date'),
        ]


class ScheduleOverride(models.Model):
    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    date = models.DateField()
    availability = models.CharField(max_length=12, choices=Availability.choices)

    reason = models.CharField(max_length=500, blank=True)
    modified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    modified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('intern', 'date'), name='schedule_unique_override')]


class AvailabilityRequest(models.Model):
    class Kind(models.TextChoices):
        ABSENCE = 'absence', 'Whole-day absence'
        MORNING = 'morning', 'Half-day – morning shift only'
        AFTERNOON = 'afternoon', 'Half-day – afternoon shift only'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'
        CANCELLED = 'cancelled', 'Cancelled'

    intern = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='availability_requests')
    date = models.DateField()
    kind = models.CharField(max_length=12, choices=Kind.choices)
    reason = models.TextField(max_length=1000)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_availability_requests')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(max_length=1000, blank=True)

    class Meta:
        ordering = ('-submitted_at', '-pk')
        constraints = [
            models.UniqueConstraint(fields=('intern', 'date'), condition=models.Q(status__in=('pending', 'approved')),
                                    name='schedule_one_open_request_per_day'),
        ]
