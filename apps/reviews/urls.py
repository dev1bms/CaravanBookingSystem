"""URL routes for reviews."""

from django.urls import path

from .views import ReviewCreateView

app_name = "reviews"

urlpatterns = [
    path("<int:booking_id>/", ReviewCreateView.as_view(), name="create"),
]
