"""Stránka Zálohy. Pro kohokoli kromě superusera neexistuje."""

from collections.abc import Callable
from functools import wraps
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.http import (
    Http404,
    HttpRequest,
    HttpResponse,
    StreamingHttpResponse,
)
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST

from common.permissions import is_active_superuser

from .common import BackupError, backup_is_running
from .forms import DownloadBackupForm
from .services import back_up, open_download, read_target
from .state import read_state


def _superuser_only(
    view: Callable[..., HttpResponse],
) -> Callable[..., HttpResponse]:
    @wraps(view)
    def wrapped(request: HttpRequest) -> HttpResponse:
        if not is_active_superuser(actor=request.user):
            raise Http404("Stránka nebyla nalezena.")
        return view(request)

    return wrapped


def _page(
    request: HttpRequest,
    *,
    form: DownloadBackupForm | None = None,
    error: BackupError | None = None,
) -> HttpResponse:
    state = read_state()
    target = target_error = None
    try:
        target = read_target(state)
    except BackupError as problem:
        target_error = problem
    return render(
        request,
        "backups/index.html",
        {
            "state": state,
            "target": target,
            "target_error": target_error,
            "is_running": backup_is_running(Path(settings.BACKUP_WORK_DIR)),
            "form": form or DownloadBackupForm(user=request.user),
            "error": error,
        },
        status=409 if error else 200,
    )


@never_cache
@_superuser_only
@require_GET
def index(request: HttpRequest) -> HttpResponse:
    return _page(request)


@never_cache
@_superuser_only
@require_POST
def create(request: HttpRequest) -> HttpResponse:
    try:
        backup = back_up(settings.BACKUP_TARGET_DIR)
    except BackupError as error:
        return _page(request, error=error)
    messages.success(
        request, f"Záloha {backup.name} je na NASu hotová a ověřená."
    )
    return redirect("backups:index")


@sensitive_post_parameters("password")
@never_cache
@_superuser_only
@require_POST
def download(request: HttpRequest) -> HttpResponse:
    form = DownloadBackupForm(request.POST, user=request.user)
    if not form.is_valid():
        return _page(request, form=form)
    try:
        stream = open_download()
    except BackupError as error:
        return _page(request, error=error)
    response = StreamingHttpResponse(stream, content_type="application/zip")
    response["Content-Length"] = str(stream.backup.size)
    response["Content-Disposition"] = (
        f'attachment; filename="{stream.backup.name}"'
    )
    response["Cache-Control"] = "private, no-store"
    response["Pragma"] = "no-cache"
    response["X-Content-Type-Options"] = "nosniff"
    return response
