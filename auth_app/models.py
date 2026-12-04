"""Account data compatible with the Academy's superuser entry point."""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower

from .managers import UserManager


class User(AbstractUser):
    """An email-authenticated account retaining an admin username."""

    email = models.EmailField(unique=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]
    objects = UserManager()

    class Meta:
        """Keep account ordering and email uniqueness consistent in storage."""
        verbose_name = "user"
        verbose_name_plural = "users"
        ordering = ["email"]
        constraints = [
            models.UniqueConstraint(Lower("email"), name="unique_user_email"),
        ]

    def __str__(self):
        """Identify accounts by email in admin labels and selections."""
        return self.email
