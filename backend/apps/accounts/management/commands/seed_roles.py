from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

class Command(BaseCommand):
    help = 'Create Admin and Intern groups without elevating any account.'

    def handle(self, *args, **options):
        for name in ('Admin','Intern'):
            Group.objects.get_or_create(name=name)
        self.stdout.write(self.style.SUCCESS('Admin and Intern groups are ready. No roles were assigned.'))
