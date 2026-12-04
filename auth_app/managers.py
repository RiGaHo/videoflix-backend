"""Account creation shared by management commands and registration."""

from django.contrib.auth.models import UserManager as DjangoUserManager


class UserManager(DjangoUserManager):
    """Default application usernames to normalized email addresses."""

    def _create_user(self, username, email, password, **extra_fields):
        """Normalize email identities for signup and management commands."""
        email = self.normalize_email(email).lower()
        return super()._create_user(
            username or email, email, password, **extra_fields
        )

    def create_user(self, username=None, email=None, password=None, **extra):
        """Support both email-only registration and standard Django calls."""
        return super().create_user(username, email, password, **extra)

    def create_superuser(
        self, username=None, email=None, password=None, **extra
    ):
        """Preserve the original entry point's explicit username."""
        return super().create_superuser(username, email, password, **extra)
