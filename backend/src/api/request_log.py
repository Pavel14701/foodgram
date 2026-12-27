"""Access-лог и сквозной request-id (заголовок X-Request-ID).

Входящий валидный заголовок сохраняется (корреляция nginx->gunicorn->Django),
иначе генерируется новый. request_id попадает в каждую запись запроса через
`structlog.contextvars` (formatter с merge_contextvars) и в access-строку
явным полем. duration_ms - время до возврата response: для streaming-
эндпоинтов (PDF) не включает отдачу тела.
"""

import re
import time
import uuid
from collections.abc import Callable

import structlog
from django.http import HttpRequest, HttpResponse

logger = structlog.get_logger(__name__)

_REQUEST_ID_RE = re.compile(r"[A-Za-z0-9-]{8,64}")


class RequestLoggingMiddleware:
    """X-Request-ID + одна access-строка на запрос."""

    def __init__(
        self, get_response: Callable[[HttpRequest], HttpResponse]
    ) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = (
            incoming
            if _REQUEST_ID_RE.fullmatch(incoming)
            else uuid.uuid4().hex
        )
        request.META["REQUEST_ID"] = request_id
        structlog.contextvars.bind_contextvars(request_id=request_id)

        started = time.perf_counter()
        response = self.get_response(request)
        duration_ms = round((time.perf_counter() - started) * 1000, 2)

        user = getattr(request, "user", None)
        user_tag = getattr(user, "pk", None) or "anon"
        logger.info(
            "http_request",
            method=request.method,
            path=request.path,
            status=response.status_code,
            duration_ms=duration_ms,
            user=user_tag,
            request_id=request_id,
        )
        response["X-Request-ID"] = request_id
        return response
