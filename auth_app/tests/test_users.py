"""Account persistence and original entry point compatibility."""

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from auth_app.models import User


class UserTests(TestCase):
    def test_email_registration_hashes_password(self):
        user = User.objects.create_user(
            email="Viewer@Example.com", password="safe-password"
        )
        self.assertEqual(user.email, "viewer@example.com")
        self.assertEqual(user.username, user.email)
        self.assertTrue(user.check_password("safe-password"))
        self.assertNotEqual(user.password, "safe-password")
        self.assertEqual(str(user), user.email)

    def test_original_entrypoint_creates_superuser(self):
        user = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="adminpass"
        )
        self.assertTrue(User.objects.filter(username="admin").exists())
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.client.force_login(user)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)

    def test_case_insensitive_email_constraint(self):
        User.objects.create_user(email="viewer@example.com", password="secret")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create(
                username="other", email="VIEWER@example.com", password="!"
            )

    def test_superuser_cannot_disable_staff(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com", password="secret", is_staff=False
            )
