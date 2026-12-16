from django.core.exceptions import PermissionDenied
from django.db.models import Q

from apps.accounts.models import User
from apps.accounts.roles import ADMIN, INTERN, MENTOR
from apps.common.permissions import is_portal_admin

from .models import Task


def task_access(user):
    if is_portal_admin(user):
        return 'admin'
    roles = set(user.groups.values_list('name', flat=True))
    if MENTOR in roles:
        return 'mentor'
    if INTERN in roles:
        return 'intern'
    raise PermissionDenied


def assignable_interns(user, role):
    interns = User.objects.filter(is_active=True, groups__name=INTERN, is_superuser=False).exclude(groups__name=ADMIN)
    if role == 'mentor':
        interns = interns.filter(mentor=user)
    return interns.order_by('last_name', 'first_name', 'username')


def visible_tasks(user, role):
    tasks = Task.objects.filter(assigned=True).select_related('intern', 'created_by')
    if role == 'mentor':
        return tasks.filter(intern__mentor=user)
    if role == 'intern':
        return tasks.filter(intern=user)
    return tasks


def daily_tasks(intern, work_date, kind):
    tasks = Task.objects.filter(intern=intern, assigned=True)
    unfinished = Q(start_date__lte=work_date, status__in=(Task.Status.PENDING, Task.Status.IN_PROGRESS))
    if kind == 'sod':
        return tasks.filter(Q(start_date=work_date) | unfinished)
    return tasks.filter(unfinished | Q(status=Task.Status.COMPLETED, completed_at__date=work_date))


def task_preview(user):
    tasks = user.tasks.filter(assigned=True).exclude(status=Task.Status.COMPLETED)
    return {'preview_tasks': tasks.order_by('-created_at', '-pk')[:4], 'open_task_count': tasks.count()}
