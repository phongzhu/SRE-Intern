from functools import partial

from django.db import transaction


def save_resource(form, *, previous_document):
    resource = form.save()
    if previous_document and previous_document != resource.document.name:
        transaction.on_commit(partial(resource.document.storage.delete, previous_document), robust=True)
    return resource
