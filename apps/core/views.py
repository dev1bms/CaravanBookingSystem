"""Public views for core (home, contact)."""

from django.views.generic import TemplateView

from apps.caravans.models import Caravan


class HomeView(TemplateView):
    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["featured_caravans"] = (
            Caravan.objects.filter(is_active=True)
            .prefetch_related("images", "amenities")[:6]
        )
        return ctx


class ContactView(TemplateView):
    template_name = "core/contact.html"
