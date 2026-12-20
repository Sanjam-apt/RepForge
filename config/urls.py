
from django.contrib import admin
from django.urls import include, path

from workouts.progress_views import progress_page


urlpatterns = [
    path("admin/", admin.site.urls),

    path(
        "exercises/",
        include("workouts.urls"),
    ),

    path(
        "workouts/",
        include("workouts.session_urls"),
    ),

    path(
        "records/",
        include("workouts.record_urls"),
    ),

    path(
        "progress/",
        progress_page,
        name="progress",
    ),

    path("", include("accounts.urls")),
]
