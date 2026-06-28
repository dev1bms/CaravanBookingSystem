"""Development settings."""

from .base import *  # noqa: F401,F403

DEBUG = True

ALLOWED_HOSTS = ["*"]

# Dev-only convenience tooling.
INSTALLED_APPS += ["django_extensions"]  # noqa: F405

# Show outgoing email in the console.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
