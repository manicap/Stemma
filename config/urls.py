"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path("ucet/", include("accounts.urls")),
    path("osoby/", include("people.urls")),
    path("kos/", include("people.trash_urls")),
    path("mista/", include("places.urls")),
    path("materialy/", include("materials.urls")),
    path("zalohy/", include("backups.urls")),
    path("", include("common.urls")),
]

handler404 = "people.views.not_found"
handler403 = "common.views.forbidden"
