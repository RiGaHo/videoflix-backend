"""Commit-aware processing and cleanup for admin and ORM changes."""

import logging
from functools import partial

import django_rq
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .cache import invalidate_catalogue
from .files import remove_assets
from .models import Video
from .tasks import process_video

logger = logging.getLogger(__name__)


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


def enqueue_video(video_id, source_name):
    """Record queue failures on the video as well as in the server log."""
    try:
        queue = django_rq.get_queue("default")
        queue.enqueue(process_video, video_id, source_name)
    except Exception as error:
        Video.objects.filter(pk=video_id, source=source_name).update(
            status=Video.Status.FAILED, processing_error=str(error)
        )
        logger.exception("Could not enqueue video %s", video_id)
        raise


def clean_replaced_uploads(previous, current):
    """Delete superseded uploads after the replacement is committed."""
    source = previous.source.name if previous.source != current.source else ""
    thumbnail = (previous.thumbnail.name
                 if previous.thumbnail != current.thumbnail else "")
    remove_assets(source=source, thumbnail=thumbnail)


@receiver(post_delete, sender=Video)
def video_deleted(sender, instance, **kwargs):
    """Invalidate metadata and delete this video's files after commit."""
    transaction.on_commit(invalidate_catalogue)
    transaction.on_commit(partial(
        remove_assets, instance.source.name, instance.thumbnail.name,
        instance.hls_directory,
    ))


def schedule_video(video):
    """Persist pending state even when a caller saved only the source field."""
    Video.objects.filter(pk=video.pk).update(
        status=Video.Status.PENDING, processing_error=""
    )
    transaction.on_commit(partial(enqueue_video, video.pk, video.source.name))
