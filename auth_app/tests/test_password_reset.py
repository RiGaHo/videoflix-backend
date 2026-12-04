"""Reset email links, password replacement and single-use token behavior."""

from urllib.parse import parse_qs, urlparse

from django.core import mail
from django.test import override_settings
from rest_framework.test import APITestCase

from auth_app.models import User


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetTests(APITestCase):
    """Protect recovery mail, password replacement and link consumption."""
    def setUp(self):
        """Prepare an active account and matching replacement passwords."""
        self.user = User.objects.create_user(
            email="viewer@example.com", password="old-password"
        )
        self.passwords = {
            "new_password": "newsecurepassword",
            "confirm_password": "newsecurepassword",
        }

    def request_reset(self, email="viewer@example.com"):
        """Submit recovery requests for known and unknown account scenarios."""
        return self.client.post("/api/password_reset/", {"email": email})

    def confirm_url(self):
        """Use emailed recovery credentials for API confirmation tests."""
        link = next(line for line in mail.outbox[0].body.splitlines()
                    if line.startswith("http"))
        params = parse_qs(urlparse(link).query)
        uid, token = params["uid"][0], params["token"][0]
        return f"/api/password_confirm/{uid}/{token}/"

    def test_reset_response_does_not_disclose_account(self):
        """Keep account existence private in recovery responses."""
        present = self.request_reset()
        absent = self.request_reset("absent@example.com")
        self.assertEqual(present.status_code, 200)
        self.assertEqual(absent.status_code, 200)
        self.assertEqual(present.data, absent.data)
        self.assertEqual(present.data, {"detail": (
            "An email has been sent to reset your password."
        )})
        self.assertEqual(len(mail.outbox), 1)

    def test_reset_email_uses_frontend_link_and_design(self):
        """Verify recovery mail directs users to the supplied frontend form."""
        self.request_reset()
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.user.email])
        self.assertEqual(message.subject, "Reset your Password")
        self.assertIn("/pages/auth/confirm_password.html?uid=", message.body)
        self.assertIn("24 hours", message.body)
        html = message.alternatives[0].content
        self.assertIn("Reset password", html)
        self.assertIn("max-width:640px", html)
        self.assertIn("cid:videoflix-logo", html)

    def test_reset_replaces_password_and_consumes_token(self):
        """Check password replacement and reject recovery link reuse."""
        self.request_reset()
        url = self.confirm_url()
        response = self.client.post(url, self.passwords)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {
            "detail": "Your Password has been successfully reset.",
        })
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("newsecurepassword"))
        self.assertFalse(self.user.check_password("old-password"))
        repeated = self.client.post(url, self.passwords)
        self.assertEqual(repeated.status_code, 400)

    def test_login_with_changed_password(self):
        """Verify recovered accounts can authenticate with the new password."""
        self.request_reset()
        self.client.post(self.confirm_url(), self.passwords)
        response = self.client.post("/api/login/", {
            "email": self.user.email, "password": "newsecurepassword",
        })
        self.assertEqual(response.status_code, 200)

    def test_password_mismatch_does_not_change_hash(self):
        """Keep the existing password when confirmation fields disagree."""
        self.request_reset()
        self.passwords["confirm_password"] = "different"
        response = self.client.post(self.confirm_url(), self.passwords)
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("old-password"))

    def test_invalid_link_does_not_change_hash(self):
        """Protect the password against invalid recovery credentials."""
        url = "/api/password_confirm/bad/bad/"
        response = self.client.post(url, self.passwords)
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("old-password"))

    def test_inactive_account_receives_no_reset_email(self):
        """Keep inactive accounts ineligible for password recovery mail."""
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.request_reset().status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_unusable_password_receives_no_reset_email(self):
        """Avoid recovery mail for accounts without a usable password."""
        self.user.set_unusable_password()
        self.user.save()
        self.assertEqual(self.request_reset().status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
