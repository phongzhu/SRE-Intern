from contextvars import ContextVar

from django.db import transaction

current_request = ContextVar('audit_request', default=None)
TRACKED_AREAS = {'accounts', 'resources', 'reporting', 'sandbox', 'notifications', 'admin'}


class AuditRequestMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = current_request.set(request)
        try:
            return self.get_response(request)
        finally:
            current_request.reset(token)

    def process_view(self, request, view, args, kwargs):
        if request.method not in {'GET', 'HEAD', 'OPTIONS', 'TRACE'} and (
            request.resolver_match.namespace in TRACKED_AREAS
        ):
            with transaction.atomic():
                return view(request, *args, **kwargs)
        return None
