"""Isolated temporary media and Redis namespace for video tests."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from auth_app.models import User
from video_app.models import Video


class VideoTestCase(APITestCase):
    """Isolate video test media, cache keys and queued work."""
    def setUp(self):
        """Prepare disposable media and cache state with a mocked queue."""
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.media = Path(temporary.name)
        backend = settings.CACHES["default"] | {"KEY_PREFIX": "vf-test"}
        caches = {"default": backend}
        override = override_settings(MEDIA_ROOT=self.media, CACHES=caches)
        self.enterContext(override)
        self.addCleanup(cache.clear)
        cache.clear()
        queued = patch("video_app.tasks.enqueue_video")
        self.queue = self.enterContext(queued)

    def make_video(self, **changes):
        """Create a video and run commit callbacks for lifecycle assertions."""
        values = {"title": "Film", "description": "Description",
                  "category": "Drama", "source": "sources/test.mp4"}
        with self.captureOnCommitCallbacks(execute=True):
            return Video.objects.create(**(values | changes))

    def authenticate(self):
        """Establish real JWT cookies for protected media requests."""
        self.user = User.objects.create_user(
            email="viewer@example.com", password="securepassword"
        )
        response = self.client.post("/api/login/", {
            "email": self.user.email, "password": "securepassword",
        })
        self.assertEqual(response.status_code, 200)

    def file_bytes(self, response):
        """Collect streamed response chunks for media content assertions."""
        content = b"".join(response.streaming_content)
        return content
