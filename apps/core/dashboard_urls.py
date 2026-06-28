"""Staff dashboard URL routes."""

from django.urls import path

from . import dashboard

app_name = "dashboard"

urlpatterns = [
    path("", dashboard.DashboardHome.as_view(), name="home"),
    path("bookings/", dashboard.DashboardBookings.as_view(), name="bookings"),
    path("bookings/<int:pk>/<str:action>/", dashboard.BookingAction.as_view(), name="booking_action"),
    path("caravans/", dashboard.DashboardCaravans.as_view(), name="caravans"),
    path("caravans/<int:pk>/toggle/", dashboard.CaravanToggle.as_view(), name="caravan_toggle"),
    path("customers/", dashboard.DashboardCustomers.as_view(), name="customers"),
    path("reviews/", dashboard.DashboardReviews.as_view(), name="reviews"),
    path("reviews/<int:pk>/<str:action>/", dashboard.ReviewAction.as_view(), name="review_action"),
    path("settings/", dashboard.DashboardSettings.as_view(), name="settings"),
]
