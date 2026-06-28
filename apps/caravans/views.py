"""Public read-only views for caravans."""

from django.views.generic import DetailView, ListView

from .models import Caravan


class CaravanListView(ListView):
    template_name = "caravans/caravan_list.html"
    context_object_name = "caravans"

    def get_queryset(self):
        return (
            Caravan.objects.filter(is_active=True)
            .prefetch_related("images", "amenities")
        )


class CaravanDetailView(DetailView):
    template_name = "caravans/caravan_detail.html"
    context_object_name = "caravan"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return (
            Caravan.objects.filter(is_active=True)
            .prefetch_related("images", "amenities", "reviews")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        caravan = self.object
        ctx["reviews"] = caravan.approved_reviews()
        ctx["average_rating"] = caravan.average_rating()
        return ctx
