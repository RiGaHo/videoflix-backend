"""Account administration using Django's password-aware forms."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class AccountAdmin(UserAdmin):
    """Include the required login email in Django's account creation form."""

    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Contact information", {"fields": ("email",)}),
    )
