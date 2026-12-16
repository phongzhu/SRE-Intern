from django.db.models import Q

from apps.accounts.roles import INTERN, MENTOR
from apps.common.permissions import is_portal_admin

from ..models import Resource


def can_add_resources(user):
    return is_portal_admin(user) or user.groups.filter(name=MENTOR).exists()


def visible_resources(user):
    resources = Resource.objects.select_related('mentor')
    if is_portal_admin(user):
        return resources
    roles = set(user.groups.values_list('name', flat=True))
    access = Q(mentor__isnull=True, is_published=True)
    if MENTOR in roles:
        access |= Q(mentor=user)
    if INTERN in roles and user.mentor_id:
        access |= Q(mentor_id=user.mentor_id, is_published=True) & (
            Q(audience=Resource.Audience.ALL) | Q(pk__in=user.selected_resources.values('pk'))
        )
    return resources.filter(access)


def filter_resources(resources, *, query, kind, status):
    if query:
        resources = resources.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if kind:
        resources = resources.filter(resource_type__iexact=kind)
    if status in ('published', 'draft'):
        resources = resources.filter(is_published=(status == 'published'))
    return resources
