"""Expiry, purpose separation and account state for emailed tokens."""

from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APITestCase

from auth_app.models import User
from auth_app.tokens import activation_token


class TokenLifecycleTests(APITestCase):
    """Protect email-token expiry, purpose separation and account state."""
    def setUp(self):
        """Prepare an inactive account and recovery inputs for token tests."""
        self.user = User.objects.create_user(
            email="viewer@example.com", password="securepassword",
            is_active=False,
        )
        self.uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        self.passwords = {
            "new_password": "replacement-password",
            "confirm_password": "replacement-password",
        }

    def activation(self, token):
        """Submit an activation token for the fixture account."""
        return self.client.get(f"/api/activate/{self.uid}/{token}/")

    def confirm(self, token):
        """Submit replacement passwords with the token under examination."""
        url = f"/api/password_confirm/{self.uid}/{token}/"
        return self.client.post(url, self.passwords)

    def expired_token(self, generator):
        """Issue an older token to exercise expiry without waiting."""
        earlier = datetime.now() - timedelta(days=2)
        with patch.object(generator, "_now", return_value=earlier):
            return generator.make_token(self.user)

    def test_expired_activation_is_rejected(self):
        """Ensure expired links cannot activate an account."""
        response = self.activation(self.expired_token(activation_token))
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_reset_token_cannot_activate(self):
        """Prevent recovery credentials from being used for activation."""
        token = default_token_generator.make_token(self.user)
        self.assertEqual(self.activation(token).status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_activation_token_cannot_reset(self):
        """Prevent activation credentials from replacing a password."""
        self.user.is_active = True
        self.user.save()
        token = activation_token.make_token(self.user)
        self.assertEqual(self.confirm(token).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("securepassword"))

    def test_expired_reset_is_rejected(self):
        """Ensure expired recovery links leave the existing password intact."""
        self.user.is_active = True
        self.user.save()
        token = self.expired_token(default_token_generator)
        self.assertEqual(self.confirm(token).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("securepassword"))

    def test_inactive_user_cannot_consume_reset(self):
        """Protect inactive accounts from password changes through recovery."""
        token = default_token_generator.make_token(self.user)
        self.assertEqual(self.confirm(token).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("securepassword"))

    def test_short_password_does_not_consume_valid_reset(self):
        """Keep a valid recovery link usable after weak-password rejection."""
        self.user.is_active = True
        self.user.save()
        token = default_token_generator.make_token(self.user)
        self.passwords = {"new_password": "short", "confirm_password": "short"}
        self.assertEqual(self.confirm(token).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(default_token_generator.check_token(self.user, token))
