from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from .views import StemmaPasswordChangeView

app_name = "accounts"

urlpatterns = [
    path(
        "prihlaseni/",
        LoginView.as_view(
            template_name="registration/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("odhlaseni/", LogoutView.as_view(), name="logout"),
    path(
        "heslo/",
        StemmaPasswordChangeView.as_view(),
        name="password-change",
    ),
]
