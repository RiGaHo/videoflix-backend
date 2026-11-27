"""Project routing."""

from django.contrib import admin
from django.urls import include, path

from video_app.api.views import ThumbnailView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("auth_app.api.urls")),
    path("api/", include("video_app.api.urls")),
    path("media/thumbnails/<str:filename>", ThumbnailView.as_view()),
]
