from django.urls import path

from . import views
from .date_views import date_preview

app_name = "common"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("datum/", date_preview, name="date-preview"),
    path("stav/", views.health, name="health"),
]
