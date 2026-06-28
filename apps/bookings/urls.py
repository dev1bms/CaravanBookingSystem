"""URL routes for the booking flow."""

from django.urls import path

from . import views

app_name = "bookings"

urlpatterns = [
    # Specific (int + suffix) routes first so they win over the <slug> catch-all.
    path("<int:pk>/payment/", views.PaymentView.as_view(), name="payment"),
    path("<int:pk>/summary/", views.BookingDetailView.as_view(), name="detail"),
    path("<slug:slug>/", views.BookingCreateView.as_view(), name="create"),
]
