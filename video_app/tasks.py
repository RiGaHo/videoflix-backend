"""RQ jobs that publish complete HLS output after successful conversion."""

import logging
import subprocess
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import django_rq
from django.conf import settings
from django.db import transaction

from .cache import invalidate_catalogue
from .encoding import encode_video
from .files import remove_assets
from .models import Video

logger = logging.getLogger(__name__)


def process_video(video_id, source_name):
    """Claim only pending work for the currently selected source."""
    videos = Video.objects.filter(pk=video_id, source=source_name)
    claimed = videos.filter(status=Video.Status.PENDING).update(
        status=Video.Status.PROCESSING, processing_error=""
    )
    if not claimed:
        return
    try:
        convert_and_publish(videos.get())
    except Exception as error:
        record_failure(videos, error)
        raise


def convert_and_publish(video):
    """Keep partial conversions private and clean them on failure."""
    root = Path(settings.MEDIA_ROOT) / "hls"
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".processing-", dir=root) as temporary:
        staging = Path(temporary)
        encode_video(video.source.path, staging)
        publish_output(video, staging, root / uuid4().hex)


def publish_output(video, staging, destination):
    """Clean moved files if either filesystem or database publication fails."""
    preview = f"thumbnails/{uuid4().hex}.jpg"
    thumbnail = Path(settings.MEDIA_ROOT) / preview
    thumbnail.parent.mkdir(parents=True, exist_ok=True)
    output = str(destination.relative_to(settings.MEDIA_ROOT))
    try:
        (staging / "thumbnail.jpg").replace(thumbnail)
        staging.replace(destination)
        publish_record(video, output, preview)
    except Exception:
        remove_assets(thumbnail=preview, hls_directory=output)
        raise


@transaction.atomic
def publish_record(video, output, preview):
    """Lock the current row so newer edits are preserved at publication."""
    current = Video.objects.select_for_update().filter(
        pk=video.pk, source=video.source.name
    ).first()
    if current is None:
        remove_assets(thumbnail=preview, hls_directory=output)
        return
    update_published_video(current, output, preview)


def update_published_video(video, output, preview):
    """Switch to complete output and retire the previous HLS files."""
    Video.objects.filter(pk=video.pk).update(
        hls_directory=output, thumbnail=video.thumbnail.name or preview,
        status=Video.Status.READY, processing_error="",
    )
    transaction.on_commit(invalidate_catalogue, robust=True)
    cleanup = partial(remove_assets, hls_directory=video.hls_directory)
    transaction.on_commit(cleanup, robust=True)
    if video.thumbnail:
        transaction.on_commit(
            lambda: remove_assets(thumbnail=preview), robust=True
        )
    logger.info("HLS conversion complete for video %s", video.pk)


def record_failure(videos, error):
    """Preserve actionable diagnostics without exposing partial output."""
    detail = str(error)
    if isinstance(error, subprocess.CalledProcessError) and error.stderr:
        detail = error.stderr.decode(errors="replace")
    videos.update(status=Video.Status.FAILED, processing_error=detail)
    invalidate_catalogue()
    logger.exception("Video conversion failed")


def schedule_video(video):
    """Persist pending state even when a caller saved only the source field."""
    Video.objects.filter(pk=video.pk).update(
        status=Video.Status.PENDING, processing_error=""
    )
    transaction.on_commit(partial(enqueue_video, video.pk, video.source.name))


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
