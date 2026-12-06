from .base import *  # noqa: F403

DEBUG = True
# Local HTTP only, bound to loopback by Nginx in compose.yaml.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
