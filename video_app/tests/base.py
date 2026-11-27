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
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.media = Path(temporary.name)
        backend = settings.CACHES["default"] | {"KEY_PREFIX": "vf-test"}
        caches = {"default": backend}
        override = override_settings(MEDIA_ROOT=self.media, CACHES=caches)
        self.enterContext(override)
        self.addCleanup(cache.clear)
        cache.clear()
        queued = patch("video_app.signals.enqueue_video")
        self.queue = self.enterContext(queued)

    def make_video(self, **changes):
        values = {"title": "Film", "description": "Description",
                  "category": "Drama", "source": "sources/test.mp4"}
        with self.captureOnCommitCallbacks(execute=True):
            return Video.objects.create(**(values | changes))

    def authenticate(self):
        self.user = User.objects.create_user(
            email="viewer@example.com", password="securepassword"
        )
        response = self.client.post("/api/login/", {
            "email": self.user.email, "password": "securepassword",
        })
        self.assertEqual(response.status_code, 200)

    def file_bytes(self, response):
        content = b"".join(response.streaming_content)
        return content
