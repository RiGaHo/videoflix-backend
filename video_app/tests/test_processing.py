"""Real FFmpeg output, commit-aware scheduling and conversion failures."""

import json
import subprocess
from unittest.mock import patch

from django.db import transaction

from video_app.encoding import RESOLUTIONS, run_ffmpeg
from video_app.models import Video
from video_app.tasks import process_video

from .base import VideoTestCase


class ProcessingTests(VideoTestCase):
    """Protect real encoding, commit-aware scheduling and failure handling."""
    def make_source(self):
        """Generate a small real video to exercise FFmpeg conversion."""
        source = self.media / "sources/test.mp4"
        source.parent.mkdir()
        run_ffmpeg([
            "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=25",
            "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source),
        ])

    def test_real_ffmpeg_outputs_all_resolutions(self):
        """Verify HLS publication and streaming after real encoding."""
        self.make_source()
        video = self.make_video()
        with self.captureOnCommitCallbacks(execute=True):
            process_video(video.pk, video.source.name)
        video.refresh_from_db()
        self.assertEqual(video.status, Video.Status.READY)
        self.assertTrue((self.media / video.thumbnail.name).is_file())
        for resolution, height in RESOLUTIONS.items():
            self.assert_hls_files(video, resolution, height)
        self.assertFalse(list((self.media / "hls").glob(".processing-*")))
        self.assert_streaming(video)

    def assert_hls_files(self, video, resolution, height):
        """Check rendition playlists and playable segments after conversion."""
        directory = self.media / video.hls_directory / resolution
        playlist = (directory / "index.m3u8").read_text()
        self.assertIn("#EXT-X-ENDLIST", playlist)
        segments = [line for line in playlist.splitlines()
                    if line and not line.startswith("#")]
        self.assertTrue(segments)
        for segment in segments:
            self.assertTrue(segment.endswith(".ts/"))
            path = directory / segment.rstrip("/")
            self.assertGreater(path.stat().st_size, 0)
            self.assert_video_height(path, height)

    def assert_video_height(self, path, height):
        """Inspect encoded segments for the required H.264 resolution."""
        result = subprocess.run([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=height,codec_name",
            "-of", "json", str(path),
        ], check=True, capture_output=True, text=True)
        stream = json.loads(result.stdout)["streams"][0]
        self.assertEqual(stream["height"], height)
        self.assertEqual(stream["codec_name"], "h264")

    def test_conversion_failure_records_error_and_cleans_staging(self):
        """Check failed encoding records diagnostics without partial output."""
        video = self.make_video()
        error = subprocess.CalledProcessError(
            1, "ffmpeg", stderr=b"invalid input"
        )
        with patch("video_app.tasks.encode_video", side_effect=error):
            with self.assertRaises(subprocess.CalledProcessError):
                process_video(video.pk, video.source.name)
        video.refresh_from_db()
        self.assertEqual(video.status, Video.Status.FAILED)
        self.assertEqual(video.processing_error, "invalid input")
        self.assertEqual(video.hls_directory, "")
        self.assertFalse(list((self.media / "hls").iterdir()))

    def test_metadata_change_does_not_requeue(self):
        """Avoid unnecessary conversion when only a video title changes."""
        video = self.make_video()
        self.queue.reset_mock()
        video.title = "Edited title"
        with self.captureOnCommitCallbacks(execute=True):
            video.save()
        self.queue.assert_not_called()

    def test_transaction_rollback_does_not_enqueue(self):
        """Ensure rolled-back uploads cannot leave queued conversion jobs."""
        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(ValueError), transaction.atomic():
                Video.objects.create(title="Rollback", source="test.mp4")
                raise ValueError("rollback")
        self.queue.assert_not_called()
        self.assertFalse(Video.objects.exists())

    def test_changed_source_queues_after_commit(self):
        """Verify replacement work is queued only after the save commits."""
        video = self.make_video()
        self.queue.reset_mock()
        video.source = "sources/replacement.mp4"
        with self.captureOnCommitCallbacks(execute=True):
            video.save(update_fields=["source"])
            self.queue.assert_not_called()
        self.queue.assert_called_once_with(video.pk, video.source.name)

    def test_stale_job_does_not_convert_new_source(self):
        """Prevent obsolete queue arguments from converting a newer upload."""
        video = self.make_video()
        with patch("video_app.tasks.encode_video") as encode:
            process_video(video.pk, "sources/obsolete.mp4")
        encode.assert_not_called()

    def test_ready_video_is_not_converted_again(self):
        """Ensure already published videos are not claimed for conversion."""
        video = self.make_video()
        Video.objects.filter(pk=video.pk).update(status=Video.Status.READY)
        with patch("video_app.tasks.encode_video") as encode:
            process_video(video.pk, video.source.name)
        encode.assert_not_called()

    def assert_streaming(self, video):
        """Fetch generated HLS playlists and segments with authentication."""
        self.authenticate()
        for resolution in RESOLUTIONS:
            base = f"/api/video/{video.pk}/{resolution}/"
            response = self.client.get(base + "index.m3u8")
            self.assertEqual(response.status_code, 200)
            playlist = self.file_bytes(response).decode()
            segments = [line for line in playlist.splitlines()
                        if line and not line.startswith("#")]
            for name in segments:
                segment = self.client.get(base + name)
                self.assertEqual(segment.status_code, 200)
                self.assertGreater(len(self.file_bytes(segment)), 0)
