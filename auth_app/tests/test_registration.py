"""Registration contract, mail delivery and activation lifecycle."""

from urllib.parse import parse_qs, urlparse

from django.core import mail
from django.test import override_settings
from rest_framework.test import APITestCase

from auth_app.models import User


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class RegistrationTests(APITestCase):
    def setUp(self):
        self.payload = {
            "email": "viewer@example.com", "password": "securepassword",
            "confirmed_password": "securepassword",
        }

    def register(self):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/register/", self.payload)

    def activation_url(self):
        link = next(line for line in mail.outbox[0].body.splitlines()
                    if line.startswith("http"))
        params = parse_qs(urlparse(link).query)
        return f"/api/activate/{params['uid'][0]}/{params['token'][0]}/"

    def test_registration_response_and_database(self):
        response = self.register()
        user = User.objects.get()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.data), {"user", "token"})
        self.assertEqual(response.data["user"], {
            "id": user.pk, "email": self.payload["email"],
        })
        self.assertIsInstance(response.data["token"], str)
        self.assertFalse(user.is_active)
        self.assertTrue(user.check_password(self.payload["password"]))

    def test_activation_email_content(self):
        response = self.register()
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.payload["email"]])
        self.assertEqual(message.subject, "Confirm your email")
        self.assertIn("/pages/auth/activate.html?uid=", message.body)
        self.assertIn(response.data["token"], message.body)
        self.assertIn("Activate account", message.alternatives[0].content)
        self.assertIn("cid:videoflix-logo", message.alternatives[0].content)
        logo = message.attachments[0]
        self.assertEqual(logo["Content-ID"], "<videoflix-logo>")

    def test_activation_consumes_link(self):
        self.register()
        url = self.activation_url()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {
            "message": "Account successfully activated.",
        })
        self.assertTrue(User.objects.get().is_active)
        self.assertEqual(self.client.get(url).status_code, 400)

    def test_invalid_inputs_share_generic_error(self):
        cases = [{}, {"email": "bad"}, {"password": "short"},
                 {"confirmed_password": "different"}]
        for changed in cases:
            with self.subTest(changed=changed):
                data = self.payload | changed if changed else {}
                response = self.client.post("/api/register/", data)
                self.assertEqual(response.status_code, 400)
                self.assertIn("Please check your entries", str(response.data))
        self.assertFalse(User.objects.exists())

    def test_duplicate_email_is_case_insensitive(self):
        self.register()
        self.payload["email"] = "VIEWER@example.com"
        self.assertEqual(self.register().status_code, 400)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_bad_activation_does_not_activate(self):
        self.register()
        invalid_token = self.activation_url().rsplit("/", 2)[0] + "/bad/"
        for url in ["/api/activate/bad/token/", invalid_token]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.get().is_active)

    def test_registration_preserves_password_whitespace(self):
        self.payload["password"] = "  secure password  "
        self.payload["confirmed_password"] = self.payload["password"]
        self.assertEqual(self.register().status_code, 201)
        user = User.objects.get()
        self.assertTrue(user.check_password(self.payload["password"]))
        self.assertFalse(user.check_password(self.payload["password"].strip()))
