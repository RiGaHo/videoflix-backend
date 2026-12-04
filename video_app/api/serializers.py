"""The exact video catalogue representation used by the frontend."""

from rest_framework import serializers

from video_app.models import Video


class VideoSerializer(serializers.ModelSerializer):
    """Provide catalogue metadata and thumbnail URLs for the frontend."""
    thumbnail_url = serializers.ImageField(source="thumbnail", read_only=True)

    class Meta:
        """Limit catalogue output to the fields expected by the frontend."""
        model = Video
        fields = [
            "id", "created_at", "title", "description", "thumbnail_url",
            "category",
        ]
