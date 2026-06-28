"""WSGI config for Caravan Day.

Set DJANGO_SETTINGS_MODULE=config.settings.prod in the environment for
production deployments; it defaults to the dev settings otherwise.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

application = get_wsgi_application()
