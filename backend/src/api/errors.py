"""Доменные ошибки - общий словарь доменной логики и транспорта.

Единственные исключения, которые сервисы (recipes/cart/foodgram) бросают
наружу транспорта; HTTP-маппинг - в api/error_handler.py. Классы с
загрузками по ключу (ImageKey*) живут здесь, а не в аппках: их бросают
два домена (рецепты и аватары пользователя).
"""

from collections.abc import Sequence
from http import HTTPStatus


class DomainError(Exception):
    """Базовая доменная ошибка с HTTP-статусом и loc для ErrorDetail.

    Бросают с кортежем loc (литерал без мутаций); хранится списком -
    контракт ErrorDetail сериализует loc JSON-массивом.
    """

    status: int = HTTPStatus.BAD_REQUEST
    loc: Sequence[str | int] | None = None

    def __init__(
        self,
        message: str,
        *,
        loc: Sequence[str | int] | None = None,
        status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.loc = list(loc) if loc is not None else None
        if status is not None:
            self.status = status


class ImageKeyNotFound(DomainError):
    """Объект по image_key/avatar_key отсутствует в storage."""

    status = HTTPStatus.BAD_REQUEST

    def __init__(self, loc_field: str) -> None:
        super().__init__("image not found in storage", loc=(loc_field,))


class ImageKeyForbidden(DomainError):
    """Ключ принадлежит другому пользователю."""

    status = HTTPStatus.FORBIDDEN

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or "image key belongs to another user")


class AlreadyExists(DomainError):
    """Повторное создание (подписка/избранное/корзина)."""

    status = HTTPStatus.BAD_REQUEST


class NotFound(DomainError):
    """Объект не найден."""

    status = HTTPStatus.NOT_FOUND


class SelfAction(DomainError):
    """Недопустимое действие над собой (подписка на себя)."""

    status = HTTPStatus.BAD_REQUEST


def error_detail(
    msg: str,
    *,
    error_type: str,
    loc: Sequence[str | int] | None = None,
) -> dict[str, object]:
    """Элемент ErrorDetail контракта {msg, type, loc?}.

    Ключ loc отсутствует, когда его нет (контракт помечает его
    необязательным): клиентов он интересует только там, где есть.
    """
    detail: dict[str, object] = {"msg": msg, "type": error_type}
    if loc is not None:
        detail["loc"] = loc
    return detail


def error_body(*details: dict[str, object]) -> dict[str, object]:
    """Тело ErrorModel контракта: {"detail": [ErrorDetail, ...]}."""
    return {"detail": list(details)}
