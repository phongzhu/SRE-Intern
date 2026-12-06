import os
from django.core.exceptions import ImproperlyConfigured
from .base import *  # noqa: F403

# This is a configuration starting point, not a production deployment package.
if os.environ.get('PORTAL_PRODUCTION_REVIEWED') != 'true':
    raise ImproperlyConfigured('Complete docs/PRODUCTION_CHECKLIST.md before enabling production.')
DEBUG = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
# The trusted Nginx proxy must replace, rather than append, this header.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_HSTS_SECONDS = 3600
SECURE_CONTENT_TYPE_NOSNIFF = True
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.environ['EMAIL_HOST']
EMAIL_PORT = int(os.environ['EMAIL_PORT'])
EMAIL_HOST_USER = os.environ['EMAIL_HOST_USER']
EMAIL_HOST_PASSWORD = os.environ['EMAIL_HOST_PASSWORD']
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS','false').lower() == 'true'
EMAIL_USE_SSL = os.environ.get('EMAIL_USE_SSL','false').lower() == 'true'
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = os.environ['DEFAULT_FROM_EMAIL']
if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ImproperlyConfigured('Choose STARTTLS or implicit TLS, not both.')
