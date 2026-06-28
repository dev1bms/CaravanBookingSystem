"""URL routes for accounts."""

from django.contrib.auth import views as auth_views
from django.urls import path

from .forms import LoginForm
from .views import AccountView, SignUpView

app_name = "accounts"

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html", authentication_form=LoginForm
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", SignUpView.as_view(), name="signup"),
    path("", AccountView.as_view(), name="account"),
]
