"""Доменные ошибки и их HTTP-статусы."""

from http import HTTPStatus
from typing import TYPE_CHECKING

from django.db.utils import DataError
from django.http import HttpResponse
from dmr.errors import ErrorType, format_error
from dmr.errors import global_error_handler as dmr_global_error_handler

if TYPE_CHECKING:
    from dmr.controller import Controller
    from dmr.endpoint import Endpoint


class DomainError(Exception):
    """Базовая доменная ошибка с HTTP-статусом и loc для ErrorDetail."""

    status: int = 400
    loc: list[str | int] | None = None

    def __init__(
        self,
        message: str,
        *,
        loc: list[str | int] | None = None,
        status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.loc = loc
        if status is not None:
            self.status = status


class ImageKeyNotFound(DomainError):
    """Объект по image_key/avatar_key отсутствует в storage."""

    status = 400

    def __init__(self, loc_field: str) -> None:
        super().__init__("image not found in storage", loc=[loc_field])


class ImageKeyForbidden(DomainError):
    """Ключ принадлежит другому пользователю."""

    status = 403

    def __init__(self) -> None:
        super().__init__("image key belongs to another user")


class AlreadyExists(DomainError):
    """Повторное создание (подписка/избранное/корзина)."""

    status = 400


class NotFound(DomainError):
    """Объект не найден."""

    status = 404


class SelfAction(DomainError):
    """Недопустимое действие над собой (подписка на себя)."""

    status = 400


def foodgram_error_handler(
    endpoint: Endpoint,
    controller: Controller,  # type: ignore[type-arg]
    exc: Exception,
) -> HttpResponse:
    """DomainError → ErrorModel-ответ; остальное — в dmr-обработчик."""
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
        # поднимает OverflowError — нерепрезентабельный ввод = 400, не 500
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
        # psycopg поднимает DataError уже на уровне БД — это некорректный
        # ввод клиента, 400, а не 500 (найдено schemathesis-прогоном).
        return controller.to_error(
            format_error(
                "invalid text value in request",
                error_type=ErrorType.user_msg,
            ),
            status_code=HTTPStatus.BAD_REQUEST,
        )
    return dmr_global_error_handler(endpoint, controller, exc)
