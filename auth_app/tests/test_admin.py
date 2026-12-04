"""Real admin form submissions for the email-based account model."""

from django.test import TestCase
from django.urls import reverse

from auth_app.models import User


class UserAdminTests(TestCase):
    """Protect email identities and passwords through real admin forms."""
    def setUp(self):
        """Sign in an administrator and prepare valid account creation data."""
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="adminpass"
        )
        self.client.force_login(self.admin)
        self.add_url = reverse("admin:auth_app_user_add")
        self.data = {
            "username": "viewer", "email": "viewer@example.com",
            "usable_password": "true", "password1": "securepassword",
            "password2": "securepassword", "_save": "Save",
        }

    def test_add_form_requires_email(self):
        """Ensure administrators must supply an account email at creation."""
        response = self.client.get(self.add_url)
        form = response.context["adminform"].form
        self.assertIn("email", form.fields)
        self.assertTrue(form.fields["email"].required)

    def test_add_user_hashes_password(self):
        """Verify admin-created accounts store hashed password credentials."""
        response = self.client.post(self.add_url, self.data)
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="viewer")
        self.assertEqual(user.email, "viewer@example.com")
        self.assertTrue(user.check_password("securepassword"))
        self.assertNotEqual(user.password, "securepassword")

    def test_missing_and_invalid_email_rejected(self):
        """Ensure invalid emails cannot create accounts through admin."""
        for email in ["", "invalid-email"]:
            with self.subTest(email=email):
                response = self.client.post(self.add_url, self.data | {
                    "email": email,
                })
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    "email", response.context["adminform"].form.errors
                )
        self.assertFalse(User.objects.filter(username="viewer").exists())

    def test_duplicate_email_rejected_during_creation(self):
        """Reject duplicate identities in admin regardless of email casing."""
        for email in [self.admin.email, self.admin.email.upper()]:
            with self.subTest(email=email):
                response = self.client.post(self.add_url, self.data | {
                    "email": email,
                })
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["adminform"].form.errors)
        self.assertEqual(User.objects.count(), 1)

    def change_data(self, user):
        """Build a complete admin change form for account editing scenarios."""
        return {
            "username": user.username, "email": "changed@example.com",
            "first_name": "Updated", "last_name": "Viewer", "is_active": "on",
            "date_joined_0": user.date_joined.strftime("%Y-%m-%d"),
            "date_joined_1": user.date_joined.strftime("%H:%M:%S"),
            "_save": "Save",
        }

    def test_edit_preserves_password_and_changes_email(self):
        """Verify profile edits update identity fields but preserve hashes."""
        user = User.objects.create_user(
            username="viewer", email="viewer@example.com", password="secret"
        )
        password_hash = user.password
        url = reverse("admin:auth_app_user_change", args=[user.pk])
        response = self.client.post(url, self.change_data(user))
        self.assertEqual(response.status_code, 302)
        user.refresh_from_db()
        self.assertEqual(user.email, "changed@example.com")
        self.assertEqual(user.first_name, "Updated")
        self.assertEqual(user.password, password_hash)

    def test_edit_rejects_duplicate_email(self):
        """Keep existing account identities when admin email edits conflict."""
        user = User.objects.create_user(email="viewer@example.com")
        url = reverse("admin:auth_app_user_change", args=[user.pk])
        for email in [self.admin.email, self.admin.email.upper()]:
            response = self.client.post(url, self.change_data(user) | {
                "email": email,
            })
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["adminform"].form.errors)
        user.refresh_from_db()
        self.assertEqual(user.email, "viewer@example.com")
