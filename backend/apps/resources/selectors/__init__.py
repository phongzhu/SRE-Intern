from django.db.models import Q

from ..models import Resource


def visible_resources(*, administrator):
    resources = Resource.objects.all()
    return resources if administrator else resources.filter(is_published=True)


def filter_resources(resources, *, query, kind, status):
    if query:
        resources = resources.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if kind in Resource.Kind.values:
        resources = resources.filter(kind=kind)
    if status in ('published', 'draft'):
        resources = resources.filter(is_published=(status == 'published'))
    return resources
