"""Per-IP ограничение частоты публичных auth-операций (anti-spray).

Фиксированные правила по методу+пути; счётчик - примитивы окна из
api/rate_limit.py. Закрывает спрей аккаунтов с одного IP, когда
per-email лимитер обходится сменой адреса. GET не считается.

Middleware стоит ВЫШЕ обработчика ошибок DRF, поэтому не бросает
DomainError, а сам возвращает 429-ответ в формате ErrorModel.
"""

import json
from collections.abc import Callable
from http import HTTPStatus

from django.conf import settings
from django.http import HttpRequest, HttpResponse

from api.rate_limit import window_count

#: (метод, путь, scope) публичных auth-операций - ровно те, для которых
#: в контракте объявлен ответ 429.
_RULES: tuple[tuple[str, str, str], ...] = (
    ("POST", "/api/v1/auth/token/login/", "ip-login"),
    ("POST", "/api/v1/users/", "ip-register"),
    ("POST", "/api/v1/users/reset_password/", "ip-reset"),
)


class IpThrottleMiddleware:
    """Окно попыток с одного IP на публичные auth-операции."""

    def __init__(
        self, get_response: Callable[[HttpRequest], HttpResponse]
    ) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        for method, path, scope in _RULES:
            if request.method == method and request.path == path:
                ip = request.META.get("REMOTE_ADDR", "unknown")
                count = window_count(
                    scope,
                    ip,
                    window_seconds=settings.AUTH_THROTTLE_IP_WINDOW,
                )
                if count > settings.AUTH_THROTTLE_IP_LIMIT:
                    return _too_many_response(request)
                break
        return self.get_response(request)


def _too_many_response(request: HttpRequest) -> HttpResponse:
    """429 в формате ErrorModel + заголовок X-Request-ID."""
    request_id = request.META.get("REQUEST_ID", "")
    payload = {
        "detail": [
            {
                "msg": "too many requests, retry later",
                "type": "user_msg",
            },
        ],
    }
    response = HttpResponse(
        json.dumps(payload),
        status=HTTPStatus.TOO_MANY_REQUESTS,
        content_type="application/json",
    )
    if request_id:
        response["X-Request-ID"] = request_id
    return response
