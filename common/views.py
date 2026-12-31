from django.db import DatabaseError, connection
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from backups.state import get_reminder
from people.derived_selectors import get_visible_person_presentations


@require_GET
def overview(request: HttpRequest) -> HttpResponse:
    """Render the application entry point from actor-visible data."""

    presentations = get_visible_person_presentations(actor=request.user)
    return render(
        request,
        "common/overview.html",
        {
            "visible_person_count": len(presentations),
            "visible_person_presentations": presentations[:4],
            "backup_reminder": (
                get_reminder() if request.user.is_superuser else None
            ),
        },
    )


@never_cache
@require_GET
def health(request: HttpRequest) -> HttpResponse:
    """Ověř databázi pro kontrolu běhu; odpověď neobsahuje žádné údaje.

    Čte se skutečná tabulka, protože SQLite by chybějící soubor při pouhém
    připojení založil prázdný a kontrola by prošla.
    """

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM django_migrations LIMIT 1")
            ready = cursor.fetchone() is not None
    except DatabaseError:
        ready = False
    return HttpResponse(
        "ok" if ready else "nedostupne",
        content_type="text/plain; charset=utf-8",
        status=200 if ready else 503,
    )


def forbidden(request: HttpRequest, exception: Exception) -> HttpResponse:
    """Odepřená akce bez technického důvodu výjimky."""

    template_name = (
        "common/partials/forbidden.html"
        if request.headers.get("HX-Request") == "true"
        else "403.html"
    )
    return render(request, template_name, status=403)
