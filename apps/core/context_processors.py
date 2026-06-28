"""Template context processors for core."""

from .models import SiteSettings


def site_settings(request):
    """Expose the SiteSettings singleton to every template as ``site``."""
    return {"site": SiteSettings.load()}
