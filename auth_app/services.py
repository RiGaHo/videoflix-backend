"""Transactional account changes and token validation."""

from functools import partial

from django.db import transaction
from django.utils.http import urlsafe_base64_decode
from rest_framework.exceptions import ValidationError

from .emails import send_account_email
from .models import User
from .tokens import activation_token

INVALID_INPUT = "Please check your entries and try again."


@transaction.atomic
def register_user(email, password):
    """Persist an inactive account before sending its activation link."""
    user = User.objects.create_user(
        email=email, password=password, is_active=False
    )
    token = activation_token.make_token(user)
    send_email = partial(send_account_email, user, token, "activation")
    transaction.on_commit(send_email)
    return user, token


def token_user(uidb64, token, generator):
    """Resolve and lock an account inside the caller's transaction."""
    try:
        user_id = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.select_for_update().get(pk=user_id)
    except (ValueError, TypeError, OverflowError, User.DoesNotExist):
        raise ValidationError(INVALID_INPUT) from None
    if not generator.check_token(user, token):
        raise ValidationError(INVALID_INPUT)
    return user


@transaction.atomic
def activate_user(uidb64, token):
    """Consume an activation link exactly once."""
    user = token_user(uidb64, token, activation_token)
    if user.is_active:
        raise ValidationError(INVALID_INPUT)
    user.is_active = True
    user.save(update_fields=["is_active"])
