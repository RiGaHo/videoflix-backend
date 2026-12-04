"""Catalogue, cookie-protected HLS and thumbnail response contracts."""

from django.core.cache import cache
from django.urls import Resolver404, resolve

from video_app.cache import invalidate_catalogue
from video_app.models import Video

from .base import VideoTestCase


class VideoAPITests(VideoTestCase):
    """Protect catalogue, media access and cache response contracts."""
    def ready_video(self, **changes):
        """Prepare published media fixtures without running conversion."""
        video = self.make_video(**changes)
        directory = self.media / "hls" / str(video.pk) / "480p"
        directory.mkdir(parents=True)
        (directory / "index.m3u8").write_text("#EXTM3U\n000.ts/\n")
        (directory / "000.ts").write_bytes(b"\x47segment-fixture")
        Video.objects.filter(pk=video.pk).update(
            status=Video.Status.READY, hls_directory=f"hls/{video.pk}",
            thumbnail=f"thumbnails/{video.pk}.jpg",
        )
        invalidate_catalogue()
        video.refresh_from_db()
        return video

    def test_authentication_required_for_all_video_endpoints(self):
        """Protect catalogue and HLS access from missing or invalid tokens."""
        video = self.ready_video()
        paths = ["/api/video/", f"/api/video/{video.pk}/480p/index.m3u8",
                 f"/api/video/{video.pk}/480p/000.ts/"]
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)
        self.client.cookies["access_token"] = "invalid"
        self.assertEqual(self.client.get(paths[0]).status_code, 401)

    def test_list_structure_sorting_and_thumbnail_url(self):
        """Verify catalogue ordering and frontend-compatible metadata."""
        first = self.ready_video(title="Earlier")
        latest = self.ready_video(title="Latest")
        self.authenticate()
        response = self.client.get("/api/video/")
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.data, list)
        identifiers = [item["id"] for item in response.data]
        self.assertEqual(identifiers, [latest.pk, first.pk])
        self.assert_metadata(response.data[0], latest.pk)

    def assert_metadata(self, item, video_id):
        """Check catalogue fields, types and the public thumbnail URL."""
        self.assertEqual(list(item), [
            "id", "created_at", "title", "description",
            "thumbnail_url", "category",
        ])
        self.assertIsInstance(item["id"], int)
        for field in list(item)[1:]:
            self.assertIsInstance(item[field], str)
        self.assertTrue(item["created_at"].endswith("Z"))
        self.assertEqual(item["thumbnail_url"],
                         f"http://testserver/media/thumbnails/{video_id}.jpg")

    def test_playlist_and_segment_contents(self):
        """Preserve HLS payload bytes and media content types."""
        video = self.ready_video()
        self.authenticate()
        base = f"/api/video/{video.pk}/480p/"
        playlist = self.client.get(base + "index.m3u8")
        self.assertEqual(playlist.status_code, 200)
        content_type = "application/vnd.apple.mpegurl"
        self.assertEqual(playlist["Content-Type"], content_type)
        self.assertEqual(self.file_bytes(playlist), b"#EXTM3U\n000.ts/\n")
        segment = self.client.get(base + "000.ts/")
        self.assertEqual(segment.status_code, 200)
        self.assertEqual(segment["Content-Type"], "video/MP2T")
        self.assertEqual(self.file_bytes(segment), b"\x47segment-fixture")

    def test_missing_files_and_invalid_references(self):
        """Keep unavailable or unsupported media requests as HTTP 404."""
        video = self.ready_video()
        self.authenticate()
        paths = [f"{video.pk}/360p/index.m3u8", "99999/480p/index.m3u8",
                 f"{video.pk}/480p/999.ts/", f"{video.pk}/720p/index.m3u8",
                 f"{video.pk}/480p/secret.txt/"]
        for path in paths:
            with self.subTest(path=path):
                response = self.client.get("/api/video/" + path)
                self.assertEqual(response.status_code, 404)

    def test_playlist_route_has_no_trailing_slash(self):
        """Protect the distinct playlist and segment slash conventions."""
        match = resolve("/api/video/1/480p/index.m3u8")
        self.assertEqual(match.url_name, "playlist")
        segment = resolve("/api/video/1/480p/000.ts/")
        self.assertEqual(segment.url_name, "segment")
        with self.assertRaises(Resolver404):
            resolve("/api/video/1/480p/000.ts")

    def test_thumbnail_served_without_exposing_source(self):
        """Keep thumbnails public while source uploads remain inaccessible."""
        video = self.ready_video()
        directory = self.media / "thumbnails"
        directory.mkdir()
        (directory / f"{video.pk}.jpg").write_bytes(b"thumbnail-fixture")
        response = self.client.get(f"/media/thumbnails/{video.pk}.jpg")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertEqual(self.file_bytes(response), b"thumbnail-fixture")
        source = self.client.get("/media/sources/test.mp4")
        self.assertEqual(source.status_code, 404)

    def test_redis_cache_invalidates_on_metadata_change(self):
        """Verify cached catalogue reads reflect committed metadata edits."""
        video = self.ready_video()
        self.authenticate()
        self.client.get("/api/video/")
        self.assertIsNotNone(cache.get("catalogue-generation"))
        with self.assertNumQueries(1):
            self.client.get("/api/video/")
        video.title = "Updated"
        with self.captureOnCommitCallbacks(execute=True):
            video.save()
        response = self.client.get("/api/video/")
        self.assertEqual(response.data[0]["title"], "Updated")
