
from django.urls import path
from . import session_views


urlpatterns = [
    path(
        "",
        session_views.session_list,
        name="session_list",
    ),
    path(
        "new/",
        session_views.session_create,
        name="session_create",
    ),
    path(
        "<int:pk>/",
        session_views.session_detail,
        name="session_detail",
    ),
    path(
        "<int:pk>/finish/",
        session_views.session_finish,
        name="session_finish",
    ),
    path(
        "<int:pk>/sets/new/",
        session_views.set_create,
        name="set_create",
    ),
    path(
        "<int:pk>/sets/<int:set_pk>/edit/",
        session_views.set_edit,
        name="set_edit",
    ),
    path(
        "<int:pk>/sets/<int:set_pk>/delete/",
        session_views.set_delete,
        name="set_delete",
    ),
]
