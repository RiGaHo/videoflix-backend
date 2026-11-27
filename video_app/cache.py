"""Redis-backed catalogue caching with generation-based invalidation."""

from uuid import uuid4

from django.core.cache import cache

from .models import Video


def invalidate_catalogue():
    """Prevent in-flight readers from repopulating the current generation."""
    cache.set("catalogue-generation", uuid4().hex, timeout=None)


def cached_videos():
    """Cache model instances so URL construction stays request-specific."""
    generation = cache.get_or_set(
        "catalogue-generation", lambda: uuid4().hex, timeout=None
    )
    return cache.get_or_set(
        f"catalogue-{generation}",
        lambda: list(Video.objects.filter(status=Video.Status.READY)),
        timeout=60,
    )
