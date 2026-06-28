"""Account views (signup, customer area)."""

from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView

from .forms import SignUpForm


class SignUpView(CreateView):
    """Customer registration; logs the new user in on success."""

    form_class = SignUpForm
    template_name = "accounts/signup.html"
    success_url = reverse_lazy("accounts:account")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


class AccountView(LoginRequiredMixin, TemplateView):
    """Customer area: profile + the customer's own bookings."""

    template_name = "accounts/account.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["bookings"] = (
            self.request.user.bookings.select_related("caravan")
            .prefetch_related("slots")
            .order_by("-created_at")
        )
        return ctx
