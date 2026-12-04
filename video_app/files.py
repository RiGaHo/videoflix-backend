"""Collision-free storage paths for uploaded video assets."""

import shutil
from pathlib import Path
from uuid import uuid4

from django.conf import settings


def source_path(instance, filename):
    """Keep each replacement source distinct from queued older work."""
    return f"sources/{uuid4().hex}{Path(filename).suffix.lower()}"


def thumbnail_path(instance, filename):
    """Store thumbnails separately from protected video media."""
    return f"thumbnails/{uuid4().hex}{Path(filename).suffix.lower()}"


def remove_assets(source="", thumbnail="", hls_directory=""):
    """Remove obsolete assets confined to the configured media root."""
    root = Path(settings.MEDIA_ROOT).resolve()
    for name in [source, thumbnail, hls_directory]:
        path = (root / name).resolve()
        if not name or not path.is_relative_to(root) or path == root:
            continue
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)


def clean_replaced_uploads(previous, current):
    """Delete superseded uploads after the replacement is committed."""
    source = previous.source.name if previous.source != current.source else ""
    thumbnail = (previous.thumbnail.name
                 if previous.thumbnail != current.thumbnail else "")
    remove_assets(source=source, thumbnail=thumbnail)
