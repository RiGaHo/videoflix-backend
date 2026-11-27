"""Exact account routes from the endpoint specification."""

from django.urls import path

from .views import (
    ActivationView,
    LoginView,
    LogoutView,
    PasswordConfirmView,
    PasswordResetView,
    RefreshView,
    RegistrationView,
)

urlpatterns = [
    path(
        "password_reset/", PasswordResetView.as_view(), name="password_reset"
    ),
    path(
        "password_confirm/<uidb64>/<token>/",
        PasswordConfirmView.as_view(), name="password_confirm",
    ),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("token/refresh/", RefreshView.as_view(), name="refresh"),
    path("register/", RegistrationView.as_view(), name="register"),
    path(
        "activate/<uidb64>/<token>/", ActivationView.as_view(), name="activate"
    ),
]
