"""Глобальный обработчик исключений: транспорт -> ErrorModel-ответы.

Интеграция с DMR (подключается строкой в settings.DMR_SETTINGS):
DomainError из api/errors.py превращается в ErrorModel с его статусом,
транспортные эксцепции (OverflowError/DataError из schemathesis-прогонов)
маппятся в 400, остальное уходит в штатный dmr-обработчик.
"""

from http import HTTPStatus
from typing import TYPE_CHECKING

from django.db.utils import DataError
from django.http import HttpResponse
from dmr.errors import ErrorType, format_error
from dmr.errors import global_error_handler as dmr_global_error_handler

from api.errors import DomainError

if TYPE_CHECKING:
    from dmr.controller import Controller
    from dmr.endpoint import Endpoint
    from dmr.serializer import BaseSerializer


def foodgram_error_handler(
    endpoint: Endpoint,
    controller: Controller[BaseSerializer],
    exc: Exception,
) -> HttpResponse:
    """DomainError -> ErrorModel-ответ; остальное - в dmr-обработчик."""
    if isinstance(exc, DomainError):
        return controller.to_error(
            format_error(
                str(exc),
                loc=exc.loc,
                error_type=ErrorType.user_msg,
            ),
            status_code=HTTPStatus(exc.status),
        )
    if isinstance(exc, OverflowError):
        # Целое вне диапазона int64 в query/path-параметре: ORM-фильтр
        # поднимает OverflowError - нерепрезентабельный ввод = 400, не 500
        # (найдено schemathesis: /api/recipes/?author=2**63 давал 500).
        return controller.to_error(
            format_error(
                "integer value out of range",
                error_type=ErrorType.user_msg,
            ),
            status_code=HTTPStatus.BAD_REQUEST,
        )
    if isinstance(exc, DataError):
        # Недопустимый текст в запросе (например NUL 0x00 внутри tags/email):
        # psycopg поднимает DataError уже на уровне БД - это некорректный
        # ввод клиента, 400, а не 500 (найдено schemathesis-прогоном).
        return controller.to_error(
            format_error(
                "invalid text value in request",
                error_type=ErrorType.user_msg,
            ),
            status_code=HTTPStatus.BAD_REQUEST,
        )
    return dmr_global_error_handler(endpoint, controller, exc)
