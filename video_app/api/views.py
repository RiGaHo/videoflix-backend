"""Catalogue and file streaming endpoints."""

from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from video_app.cache import cached_videos

from .media import file_response, segment_file, thumbnail_file, video_file
from .serializers import VideoSerializer


class VideoListView(ListAPIView):
    serializer_class = VideoSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return cached_videos()


class PlaylistView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, movie_id, resolution):
        path = video_file(movie_id, resolution, "index.m3u8")
        return file_response(path, "application/vnd.apple.mpegurl")


class SegmentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, movie_id, resolution, segment):
        path = segment_file(movie_id, resolution, segment)
        return file_response(path, "video/MP2T")


class ThumbnailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, filename):
        return file_response(thumbnail_file(filename))
