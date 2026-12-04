"""Account application configuration."""

from django.apps import AppConfig


class AuthAppConfig(AppConfig):
    """Register account models and their display name with Django."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "auth_app"
    verbose_name = "Accounts"
