from django.urls import path

from . import views

app_name = "places"

urlpatterns = [
    path("", views.place_list, name="list"),
    path("nove/", views.place_create, name="create"),
    path("archiv/", views.place_archive_list, name="archive-list"),
    path("<int:place_id>/", views.place_detail, name="detail"),
    path("<int:place_id>/upravit/", views.place_edit, name="edit"),
    path("<int:place_id>/archivovat/", views.place_archive, name="archive"),
    path("<int:place_id>/obnovit/", views.place_restore, name="restore"),
]
