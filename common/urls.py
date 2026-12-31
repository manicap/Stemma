from django.urls import path

from . import views

app_name = "common"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("stav/", views.health, name="health"),
]
