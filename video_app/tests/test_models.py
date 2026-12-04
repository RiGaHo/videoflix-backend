"""Video metadata and admin configuration."""

from django.test import TestCase
from django.urls import reverse

from auth_app.models import User
from video_app.models import Video


class VideoModelTests(TestCase):
    """Protect video metadata defaults and admin upload availability."""
    def test_newest_video_first(self):
        """Verify stable catalogue ordering and initial processing state."""
        first = Video.objects.create(
            title="First", description="Earlier film", category="Drama",
            source="sources/first.mp4",
        )
        second = Video.objects.create(
            title="Second", description="Latest film", category="Comedy",
            source="sources/second.mp4",
        )
        self.assertEqual(list(Video.objects.all()), [second, first])
        self.assertEqual(str(second), "Second")
        self.assertEqual(second.status, Video.Status.PENDING)

    def test_video_admin_is_available(self):
        """Ensure administrators can access source and thumbnail uploads."""
        user = User.objects.create_superuser(
            email="admin@example.com", password="securepassword"
        )
        self.client.force_login(user)
        response = self.client.get(reverse("admin:video_app_video_add"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="source"')
        self.assertContains(response, 'name="thumbnail"')
