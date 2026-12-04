"""Catalogue and file streaming endpoints."""

from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from video_app.cache import cached_videos

from .media import file_response, segment_file, thumbnail_file, video_file
from .serializers import VideoSerializer


class VideoListView(ListAPIView):
    """Expose the processed catalogue to authenticated viewers."""
    serializer_class = VideoSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        """Reuse cached ready videos for the frontend catalogue response."""
        return cached_videos()


class PlaylistView(APIView):
    """Serve published HLS playlists to authenticated viewers."""
    permission_classes = [IsAuthenticated]

    def get(self, request, movie_id, resolution):
        """Resolve a published rendition and stream its HLS playlist."""
        path = video_file(movie_id, resolution, "index.m3u8")
        return file_response(path, "application/vnd.apple.mpegurl")


class SegmentView(APIView):
    """Serve validated HLS segments to authenticated viewers."""
    permission_classes = [IsAuthenticated]

    def get(self, request, movie_id, resolution, segment):
        """Resolve the requested segment and stream MPEG transport bytes."""
        path = segment_file(movie_id, resolution, segment)
        return file_response(path, "video/MP2T")


class ThumbnailView(APIView):
    """Expose referenced preview images for public catalogue thumbnails."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, filename):
        """Stream the referenced thumbnail without exposing source files."""
        return file_response(thumbnail_file(filename))
