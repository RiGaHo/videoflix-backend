"""Video application configuration."""

from django.apps import AppConfig


class VideoAppConfig(AppConfig):
    """Register the video app and initialize its model event handlers."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "video_app"
    verbose_name = "Videos"

    def ready(self):
        """Load signal receivers so ORM changes schedule work and cleanup."""
        from . import signals  # noqa: F401
