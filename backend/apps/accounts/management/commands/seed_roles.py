from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from apps.accounts.roles import PORTAL_ROLES


class Command(BaseCommand):
    help = 'Create Admin, Intern, and Mentor groups without elevating any account.'

    def handle(self, *args, **options):
        for name in PORTAL_ROLES:
            Group.objects.get_or_create(name=name)
        self.stdout.write(self.style.SUCCESS('Admin, Intern, and Mentor groups are ready. No roles were assigned.'))
