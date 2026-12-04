"""Failure paths and committed asset replacement."""

from unittest.mock import patch

from django.core.cache import cache

from video_app.cache import cached_videos
from video_app.files import remove_assets
from video_app.models import Video
from video_app.tasks import enqueue_video, publish_record

from .base import VideoTestCase


class VideoLifecycleTests(VideoTestCase):
    """Protect queue failures, retries and committed asset cleanup."""
    def test_default_queue_receives_conversion_job(self):
        """Check the default queue receives the source-specific worker call."""
        video = self.make_video()
        with patch("video_app.tasks.django_rq.get_queue") as get_queue:
            enqueue_video(video.pk, video.source.name)
        get_queue.assert_called_once_with("default")
        args = get_queue.return_value.enqueue.call_args.args
        self.assertEqual(args[0].__name__, "process_video")
        self.assertEqual(args[1:], (video.pk, video.source.name))

    def test_queue_failure_is_recorded(self):
        """Keep queue failures visible in video state and raise the error."""
        video = self.make_video()
        with patch("video_app.tasks.django_rq.get_queue") as get_queue:
            get_queue.side_effect = ConnectionError("queue unavailable")
            with self.assertRaises(ConnectionError):
                enqueue_video(video.pk, video.source.name)
        video.refresh_from_db()
        self.assertEqual(video.status, Video.Status.FAILED)
        self.assertIn("queue unavailable", video.processing_error)

    def test_failed_video_can_be_retried_by_saving(self):
        """Ensure saving a failed video schedules a fresh pending attempt."""
        video = self.make_video()
        Video.objects.filter(pk=video.pk).update(status=Video.Status.FAILED)
        self.queue.reset_mock()
        with self.captureOnCommitCallbacks(execute=True):
            video.save()
        self.queue.assert_called_once_with(video.pk, video.source.name)
        video.refresh_from_db()
        self.assertEqual(video.status, Video.Status.PENDING)

    def test_delete_removes_committed_source_and_cache(self):
        """Verify deletion waits for commit before removing files and cache."""
        video = self.make_video()
        source = self.media / video.source.name
        source.parent.mkdir()
        source.write_bytes(b"source")
        cached_videos()
        before = cache.get("catalogue-generation")
        with self.captureOnCommitCallbacks(execute=True):
            video.delete()
            self.assertTrue(source.exists())
        self.assertFalse(source.exists())
        self.assertNotEqual(before, cache.get("catalogue-generation"))

    def test_publish_does_not_overwrite_concurrent_thumbnail_edit(self):
        """Preserve a user-selected thumbnail during worker publication."""
        video = self.make_video()
        Video.objects.filter(pk=video.pk).update(thumbnail="thumbnails/user.jpg")
        with self.captureOnCommitCallbacks(execute=True):
            publish_record(video, "hls/complete", "thumbnails/generated.jpg")
        video.refresh_from_db()
        self.assertEqual(video.thumbnail.name, "thumbnails/user.jpg")
        self.assertEqual(video.hls_directory, "hls/complete")
        self.assertEqual(video.status, Video.Status.READY)

    def test_obsolete_publication_does_not_replace_current_source(self):
        """Keep stale publication from overwriting a newer source selection."""
        video = self.make_video()
        Video.objects.filter(pk=video.pk).update(source="sources/new.mp4")
        publish_record(video, "hls/obsolete", "thumbnails/obsolete.jpg")
        video.refresh_from_db()
        self.assertEqual(video.source.name, "sources/new.mp4")
        self.assertEqual(video.hls_directory, "")

    def test_cleanup_never_removes_media_root(self):
        """Ensure asset cleanup cannot delete the configured media root."""
        remove_assets(hls_directory=".")
        self.assertTrue(self.media.exists())
