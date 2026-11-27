"""Collision-free storage paths for uploaded video assets."""

from pathlib import Path
from uuid import uuid4


def source_path(instance, filename):
    """Keep each replacement source distinct from queued older work."""
    return f"sources/{uuid4().hex}{Path(filename).suffix.lower()}"


def thumbnail_path(instance, filename):
    """Store thumbnails separately from protected video media."""
    return f"thumbnails/{uuid4().hex}{Path(filename).suffix.lower()}"
