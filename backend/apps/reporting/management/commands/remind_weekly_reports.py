from datetime import timedelta

from django.core.management.base import BaseCommand
from django.urls import reverse
from django.utils import timezone

from apps.notifications.services.notifications import active_interns, notify
from apps.reporting.models import Report


class Command(BaseCommand):
    help = 'Remind active interns who have not submitted this week’s report.'

    def handle(self, *args, **options):
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        submitted = Report.objects.filter(
            kind=Report.Kind.WEEKLY, period=week_start,
        ).exclude(status=Report.Status.DRAFT).values('owner_id')
        notify(
            users=active_interns().exclude(pk__in=submitted),
            title='Weekly report submission reminder',
            message=f'Please submit your weekly report for the week of {week_start:%b %d, %Y}.',
            source='Reports', target_url=reverse('reporting:weekly_create'),
            event_key=f'reports:weekly-reminder:{week_start.isoformat()}',
        )
        self.stdout.write(f'Weekly report reminders processed for {week_start}.')
