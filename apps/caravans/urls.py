"""URL routes for caravans."""

from django.urls import path

from . import views

app_name = "caravans"

urlpatterns = [
    path("", views.CaravanListView.as_view(), name="list"),
    path("<slug:slug>/availability/", views.availability, name="availability"),
    path("<slug:slug>/", views.CaravanDetailView.as_view(), name="detail"),
]
