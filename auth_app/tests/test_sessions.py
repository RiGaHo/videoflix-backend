"""Login, cookie refresh and logout contracts against real token state."""

from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from auth_app.models import User


class SessionTests(APITestCase):
    """Protect login, refresh and logout contracts with real JWT state."""
    def setUp(self):
        """Prepare an active account and credentials for session tests."""
        self.user = User.objects.create_user(
            email="viewer@example.com", password="securepassword"
        )
        self.credentials = {
            "email": self.user.email, "password": "securepassword",
        }

    def login(self):
        """Submit fixture credentials through the frontend login contract."""
        return self.client.post("/api/login/", self.credentials, format="json")

    def refresh(self):
        """Request access renewal using the test client cookie jar."""
        return self.client.post("/api/token/refresh/")

    def test_login_contract(self):
        """Verify login exposes only the expected account response."""
        response = self.login()
        self.assertEqual(response.status_code, 200)
        expected = {"detail": "Login successful", "user": {
            "id": self.user.pk, "username": self.user.email,
        }}
        self.assertEqual(response.data, expected)

    def test_login_cookie_properties(self):
        """Keep token cookies HttpOnly with the expected scope and lifetime."""
        response = self.login()
        for name in ["access_token", "refresh_token"]:
            cookie = response.cookies[name]
            self.assertTrue(cookie["httponly"])
            self.assertEqual(cookie["samesite"], "Lax")
            self.assertEqual(cookie["path"], "/")
            self.assertGreater(int(cookie["max-age"]), 20 * 60)

    def test_wrong_and_inactive_credentials_are_indistinguishable(self):
        """Avoid revealing account state through login errors or cookies."""
        self.credentials["password"] = "incorrect"
        wrong = self.login()
        self.credentials["password"] = "securepassword"
        self.user.is_active = False
        self.user.save()
        inactive = self.login()
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(inactive.status_code, wrong.status_code)
        self.assertEqual(inactive.data, wrong.data)
        self.assertFalse(inactive.cookies)

    def test_login_normalizes_email(self):
        """Keep email login independent of address casing."""
        self.credentials["email"] = self.user.email.upper()
        self.assertEqual(self.login().status_code, 200)

    def test_refresh_replaces_access_cookie(self):
        """Verify access renewal updates both response data and the cookie."""
        self.login()
        old = self.client.cookies["access_token"].value
        response = self.client.post("/api/token/refresh/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data), {"detail", "access"})
        self.assertEqual(response.data["detail"], "Token refreshed")
        token = response.data["access"]
        self.assertEqual(response.cookies["access_token"].value, token)
        self.assertNotEqual(token, old)
        self.assertEqual(AccessToken(token)["user_id"], str(self.user.pk))

    def test_refresh_missing_and_invalid_are_distinct(self):
        """Preserve distinct errors for absent and invalid refresh cookies."""
        self.assertEqual(self.refresh().status_code, 400)
        self.client.cookies["refresh_token"] = "invalid"
        self.assertEqual(self.refresh().status_code, 401)

    def test_expired_refresh_is_rejected(self):
        """Ensure expired refresh credentials cannot renew access."""
        token = RefreshToken.for_user(self.user)
        token.set_exp(from_time=timezone.now(), lifetime=timedelta(seconds=-1))
        self.client.cookies["refresh_token"] = str(token)
        self.assertEqual(self.refresh().status_code, 401)

    def test_logout_blacklists_refresh_and_clears_cookies(self):
        """Prevent refresh reuse after logout and clear browser credentials."""
        self.login()
        refresh = self.client.cookies["refresh_token"].value
        self.client.cookies["access_token"] = "expired-access"
        response = self.client.post("/api/logout/")
        self.assertEqual(response.status_code, 200)
        message = ("Logout successful! All tokens will be deleted. "
                   "Refresh token is now invalid.")
        self.assertEqual(response.data["detail"], message)
        for name in ["access_token", "refresh_token"]:
            self.assertEqual(response.cookies[name]["max-age"], 0)
        self.client.cookies["refresh_token"] = refresh
        self.assertEqual(self.refresh().status_code, 401)

    def test_logout_missing_refresh(self):
        """Preserve the error contract when logout lacks a refresh cookie."""
        self.assertEqual(self.client.post("/api/logout/").status_code, 400)

    def test_logout_invalid_refresh(self):
        """Ensure logout rejects malformed refresh credentials."""
        self.client.cookies["refresh_token"] = "invalid"
        self.assertEqual(self.client.post("/api/logout/").status_code, 401)

    def test_refresh_does_not_require_access_cookie(self):
        """Keep access renewal possible using only a valid refresh cookie."""
        token = RefreshToken.for_user(self.user)
        self.client.cookies["refresh_token"] = str(token)
        self.assertEqual(self.refresh().status_code, 200)

    def test_inactive_user_cannot_refresh(self):
        """Ensure deactivated accounts cannot renew their access tokens."""
        self.login()
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.refresh().status_code, 401)
