"""Доменные ошибки - общий словарь доменной логики и транспорта.

Единственные исключения, которые сервисы (recipes/cart/foodgram) бросают
наружу транспорта; HTTP-маппинг - в api/error_handler.py. Классы с
загрузками по ключу (ImageKey*) живут здесь, а не в аппках: их бросают
два домена (рецепты и аватары пользователя).
"""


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
