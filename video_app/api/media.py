"""Resolve protected media within the selected video's published directory."""

import re
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from video_app.encoding import RESOLUTIONS
from video_app.models import Video


def video_file(movie_id, resolution, filename):
    """Reject unsupported resolutions and unpublished or missing media."""
    if resolution not in RESOLUTIONS:
        raise Http404
    video = get_object_or_404(Video, pk=movie_id, status=Video.Status.READY)
    if not video.hls_directory:
        raise Http404
    root = Path(settings.MEDIA_ROOT).resolve()
    directory = (root / video.hls_directory / resolution).resolve()
    if not directory.is_relative_to(root / "hls"):
        raise Http404
    return directory / filename


def segment_file(movie_id, resolution, segment):
    """Only serve generated TS filenames, never arbitrary relative paths."""
    if not re.fullmatch(r"[0-9]+\.ts", segment):
        raise Http404
    return video_file(movie_id, resolution, segment)


def file_response(path, content_type=None):
    """Stream bytes without loading a complete video segment into memory."""
    try:
        stream = path.open("rb")
    except (FileNotFoundError, IsADirectoryError):
        raise Http404 from None
    return FileResponse(stream, content_type=content_type)


def thumbnail_file(filename):
    """Expose only referenced thumbnails; source and HLS paths stay private."""
    name = f"thumbnails/{filename}"
    get_object_or_404(Video, thumbnail=name)
    return Path(settings.MEDIA_ROOT) / name
