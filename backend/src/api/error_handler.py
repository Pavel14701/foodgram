"""Глобальный обработчик исключений DRF: транспорт -> ErrorModel-ответы.

Подключается настройкой REST_FRAMEWORK["EXCEPTION_HANDLER"].
DomainError из api/errors.py превращается в ErrorModel с его статусом;
транспортные эксцепции (OverflowError/DataError из schemathesis-
прогонов) маппятся в 400; остальное разбирает штатный обработчик DRF,
тело которого приводится к формату контракта
ErrorModel {detail: [{msg, type, loc?}]}.
"""

from http import HTTPStatus
from typing import cast

from django.db.utils import DataError
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from api.errors import DomainError, error_body, error_detail

_SECURITY_MSG = "Not authenticated"


def foodgram_error_handler(
    exc: Exception,
    context: dict[str, object],
) -> Response | None:
    """DomainError и известные транспортные случаи -> ErrorModel-ответ.

    None означает "не наш случай": DRF перебросит исключение выше,
    django.request залогирует его как 500 (X-Request-ID при этом
    остаётся в ответе через api.request_log).
    """
    if isinstance(exc, DomainError):
        return Response(
            error_body(
                error_detail(str(exc), error_type="user_msg", loc=exc.loc),
            ),
            status=exc.status,
        )
    if isinstance(exc, OverflowError):
        # Целое вне диапазона int64 в query/path-параметре: ORM-фильтр
        # поднимает OverflowError - нерепрезентабельный ввод = 400, не 500
        # (найдено schemathesis: /api/recipes/?author=2**63 давал 500).
        return _plain_bad_request("integer value out of range")
    if isinstance(exc, DataError):
        # Недопустимый текст в запросе (например NUL 0x00 внутри tags/email):
        # psycopg поднимает DataError уже на уровне БД - это некорректный
        # ввод клиента, 400, а не 500 (найдено schemathesis-прогоном).
        return _plain_bad_request("invalid text value in request")
    response = drf_exception_handler(exc, context)
    if response is None:
        return None
    response.data = _to_error_model(response.data, exc)
    return response


def _plain_bad_request(msg: str) -> Response:
    """400 ErrorModel без loc (нерепрезентабельный ввод)."""
    return Response(
        error_body(error_detail(msg, error_type="user_msg")),
        status=HTTPStatus.BAD_REQUEST,
    )


def _to_error_model(data: object, exc: Exception) -> dict[str, object]:
    """Тело DRF -> ErrorModel контракта {detail: [ErrorDetail, ...]}."""
    if isinstance(exc, AuthenticationFailed | NotAuthenticated):
        return error_body(
            error_detail(_SECURITY_MSG, error_type="security"),
        )
    details: list[dict[str, object]] = []
    _flatten(data, [], error_type(exc), details)
    if not details:
        details = [error_detail(str(data), error_type=error_type(exc))]
    return error_body(*details)


def error_type(exc: Exception) -> str:
    """Type ErrorDetail: security у auth, value_error у валидации."""
    if isinstance(exc, AuthenticationFailed | NotAuthenticated):
        return "security"
    if isinstance(exc, ValidationError):
        return "value_error"
    return "user_msg"


def _flatten(
    node: object,
    loc: list[str | int],
    kind: str,
    acc: list[dict[str, object]],
) -> None:
    """Обход тела ошибки DRF: ключи и индексы становятся loc.

    Список из скаляров - набор сообщений одного поля (индекс в loc не
    нужен); словари внутри списка - построчные ошибки (индекс входит).
    """
    if isinstance(node, dict):
        mapping = cast("dict[str, object]", node)
        for key, value in mapping.items():
            # non_field_errors - служебный ключ DRF: контракт запрещает
            # его в теле ошибки, поэтому в loc он не попадает.
            next_loc = loc if key == "non_field_errors" else [*loc, str(key)]
            _flatten(value, next_loc, kind, acc)
        return
    if isinstance(node, list):
        items = cast("list[object]", node)
        if all(isinstance(item, dict | list) for item in items):
            for index, value in enumerate(items):
                _flatten(value, [*loc, index], kind, acc)
            return
        for item in items:
            acc.append(
                error_detail(str(item), error_type=kind, loc=loc or None),
            )
        return
    acc.append(error_detail(str(node), error_type=kind, loc=loc or None))
