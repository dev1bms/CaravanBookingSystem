"""Root URL configuration for Caravan Day."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    # Language switcher endpoint (set_language).
    path("i18n/", include("django.conf.urls.i18n")),
    # Public site.
    path("", include("apps.core.urls")),
    path("caravans/", include("apps.caravans.urls")),
]

# Wired in later phases:
#   path("book/", include("apps.bookings.urls")),       # Phase 3
#   path("accounts/", include("apps.accounts.urls")),   # Phase 4

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
