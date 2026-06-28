"""Public read-only views for caravans, plus the HTMX availability endpoint."""

from datetime import date as date_cls

from django.shortcuts import get_object_or_404, render
from django.views.generic import DetailView, ListView

from apps.bookings.models import Period
from apps.bookings.services import available_caravans, taken_periods

from .models import Caravan


def _parse_date(value: str | None):
    if not value:
        return None
    try:
        return date_cls.fromisoformat(value)
    except (ValueError, TypeError):
        return None


class CaravanListView(ListView):
    template_name = "caravans/caravan_list.html"
    context_object_name = "caravans"

    def get_queryset(self):
        qs = Caravan.objects.filter(is_active=True).prefetch_related("images", "amenities")
        date = _parse_date(self.request.GET.get("date"))
        period = self.request.GET.get("period")
        # Flow A: filter to caravans free for the chosen date + period.
        if date and period:
            available_ids = available_caravans(date, period).values_list("id", flat=True)
            qs = qs.filter(id__in=list(available_ids))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter_date"] = self.request.GET.get("date", "")
        ctx["filter_period"] = self.request.GET.get("period", "")
        return ctx


class CaravanDetailView(DetailView):
    template_name = "caravans/caravan_detail.html"
    context_object_name = "caravan"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return Caravan.objects.filter(is_active=True).prefetch_related(
            "images", "amenities", "reviews"
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        caravan = self.object
        ctx["reviews"] = caravan.approved_reviews()
        ctx["average_rating"] = caravan.average_rating()
        return ctx


def availability(request, slug):
    """HTMX partial: which periods are free for a caravan on a given date."""
    caravan = get_object_or_404(Caravan, slug=slug, is_active=True)
    date = _parse_date(request.GET.get("date"))
    context = {"caravan": caravan, "selected_date": date}
    if date:
        taken = taken_periods(caravan, date)
        context["periods"] = [
            {"code": p.value, "label": p.label, "taken": p.value in taken}
            for p in Period
        ]
        context["full_day_available"] = len(taken) == 0
    return render(request, "bookings/_availability_hint.html", context)
