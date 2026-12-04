"""Video uploads and processing visibility in Django Admin."""

from django.contrib import admin

from .models import Video


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    """Expose uploads and processing diagnostics for video administration."""
    list_display = ["title", "category", "created_at", "status"]
    list_filter = ["category", "status"]
    search_fields = ["title", "description"]
    readonly_fields = ["status", "processing_error", "hls_directory"]
