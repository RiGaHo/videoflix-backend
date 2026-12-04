"""Expose video thumbnails at the existing public media URLs."""

from django.urls import path

from .api.views import ThumbnailView

urlpatterns = [
    path("thumbnails/<str:filename>", ThumbnailView.as_view()),
]
