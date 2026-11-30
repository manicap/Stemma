from django.urls import path

from . import trash_views

app_name = "trash"

urlpatterns = [
    path("", trash_views.trash_list, name="list"),
    path("vysypat/", trash_views.trash_empty, name="empty"),
    path(
        "<slug:kind>/<int:pk>/obnovit/",
        trash_views.trash_restore,
        name="restore",
    ),
    path(
        "<slug:kind>/<int:pk>/smazat-trvale/",
        trash_views.trash_purge,
        name="purge",
    ),
]
