"""Cookie settings shared by login, refresh and logout."""

from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.settings import api_settings


def set_token_cookie(response, name, token):
    """Use same-site local cookies with the matching JWT lifetime."""
    lifetime = (api_settings.ACCESS_TOKEN_LIFETIME if name == "access_token"
                else api_settings.REFRESH_TOKEN_LIFETIME)
    response.set_cookie(
        name, str(token), max_age=int(lifetime.total_seconds()),
        httponly=True, samesite="Lax", path="/",
    )


def refresh_cookie(request):
    """Distinguish a missing cookie from an invalid refresh token."""
    token = request.COOKIES.get("refresh_token")
    if not token:
        raise ValidationError({"detail": "Refresh token is required."})
    return token


def clear_token_cookies(response):
    """Expire both cookies using their original path and SameSite policy."""
    for name in ["access_token", "refresh_token"]:
        response.delete_cookie(name, path="/", samesite="Lax")
