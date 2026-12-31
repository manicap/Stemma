from django.urls import path

from . import views

app_name = "backups"

urlpatterns = [
    path("", views.index, name="index"),
    path("nas/", views.create, name="create"),
    path("stahnout/", views.download, name="download"),
]
