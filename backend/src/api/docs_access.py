"""Доступ к OpenAPI-документации: staff-only в проде, открыт в dev (DEBUG).

Прод = не-DEBUG (gunicorn и тесты). Staff проходит через Django-сессию
(логин на /admin/login/) или через ``Authorization: Token <key>`` активного
staff-пользователя. Остальным — 404: не афишируем существование документации.
"""

from collections.abc import Callable
from functools import wraps

from django.conf import settings
from django.http import (
    HttpRequest,
    HttpResponseBase,
    HttpResponseNotFound,
)

from foodgram.infra.auth import find_user_by_token

DocsView = Callable[..., HttpResponseBase]


def _is_staff_request(request: HttpRequest) -> bool:
    """Сессия активного staff или токен активного staff-пользователя."""
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and user.is_staff:
        return True
    _user, token = find_user_by_token(request.META.get("HTTP_AUTHORIZATION"))
    return token is not None and token.user.is_staff


def staff_docs(view: DocsView) -> DocsView:
    """Оборачивает doc-вью (redoc/swagger/openapi.json) в access-политику."""

    @wraps(view)
    def wrapped(
        request: HttpRequest,
        *args: object,
        **kwargs: object,
    ) -> HttpResponseBase:
        if settings.DEBUG:
            return view(request, *args, **kwargs)
        if _is_staff_request(request):
            return view(request, *args, **kwargs)
        return HttpResponseNotFound(b"Not Found")

    return wrapped
