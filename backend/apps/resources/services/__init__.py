from functools import partial

from django.db import transaction


def save_resource(form, *, previous_document):
    resource = form.save()
    if previous_document and previous_document != resource.document.name:
        transaction.on_commit(partial(resource.document.storage.delete, previous_document), robust=True)
    return resource


def lock_resource_types():
    """Serialize type removal with resource writes while types are stored by name."""
    from ..models import ResourceType

    return {item.pk: item for item in ResourceType.objects.select_for_update().order_by('pk')}


def remove_resources(resources):
    for resource in resources:
        if resource.document:
            transaction.on_commit(partial(resource.document.storage.delete, resource.document.name), robust=True)
        resource.delete()
