"""Video metadata and background processing state."""

from django.db import models
from django.utils import timezone

from .files import source_path, thumbnail_path


class Video(models.Model):
    """An uploaded film and its currently published HLS assets."""

    class Status(models.TextChoices):
        """Define processing states used to coordinate jobs and publication."""
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    title = models.CharField(max_length=255)
    description = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    category = models.CharField(max_length=100)
    source = models.FileField(upload_to=source_path, max_length=255)
    thumbnail = models.ImageField(
        upload_to=thumbnail_path, max_length=255, blank=True
    )
    hls_directory = models.CharField(
        max_length=255, blank=True, editable=False
    )
    status = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING, editable=False
    )
    processing_error = models.TextField(blank=True, editable=False)

    class Meta:
        """Order the catalogue newest first with a stable tie breaker."""
        ordering = ["-created_at", "-pk"]
        verbose_name = "video"
        verbose_name_plural = "videos"

    def __str__(self):
        """Use the film title to identify videos in admin selections."""
        return self.title
