"""JWT authentication using the frontend's HttpOnly access cookie."""

from rest_framework_simplejwt.authentication import JWTAuthentication


class CookieJWTAuthentication(JWTAuthentication):
    """Delegate token verification and account checks to Simple JWT."""

    def authenticate(self, request):
        """Verify the access cookie, falling back to header authentication."""
        raw_token = request.COOKIES.get("access_token")
        if raw_token is None:
            return super().authenticate(request)
        token = self.get_validated_token(raw_token)
        return self.get_user(token), token
