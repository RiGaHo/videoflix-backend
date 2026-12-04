"""Commit-aware processing and cleanup for admin and ORM changes."""

from functools import partial

from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .cache import invalidate_catalogue
from .files import clean_replaced_uploads, remove_assets
from .models import Video
from .tasks import schedule_video


@receiver(pre_save, sender=Video)
def remember_source(sender, instance, **kwargs):
    """Detect source changes without transcoding ordinary metadata edits."""
    previous = Video.objects.filter(pk=instance.pk).first()
    instance._previous_video = previous
    instance._queue_conversion = (
        previous is None or previous.source != instance.source
        or previous.status == Video.Status.FAILED
    )
    if instance._queue_conversion:
        instance.status = Video.Status.PENDING
        instance.processing_error = ""


@receiver(post_save, sender=Video)
def video_saved(sender, instance, **kwargs):
    """Schedule expensive work only after the database transaction commits."""
    transaction.on_commit(invalidate_catalogue)
    if getattr(instance, "_queue_conversion", False):
        schedule_video(instance)
    previous = getattr(instance, "_previous_video", None)
    if previous is not None:
        cleanup = partial(clean_replaced_uploads, previous, instance)
        transaction.on_commit(cleanup)


@receiver(post_delete, sender=Video)
def video_deleted(sender, instance, **kwargs):
    """Invalidate metadata and delete this video's files after commit."""
    transaction.on_commit(invalidate_catalogue)
    transaction.on_commit(partial(
        remove_assets, instance.source.name, instance.thumbnail.name,
        instance.hls_directory,
    ))
