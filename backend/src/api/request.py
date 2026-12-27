"""Хелперы доступа к текущему пользователю/токену в контроллерах."""

from typing import TypeVar

import msgspec
from django.http import HttpRequest

from foodgram.models import AuthToken, User

T = TypeVar("T")


def current_user(request: HttpRequest) -> User | None:
    """Пользователь, установленный auth-цепочкой DMR; None для анонима."""
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", True):
        return None
    return user  # type: ignore[no-any-return]


def required_user(request: HttpRequest) -> User:
    """Пользователь обязательных эндпоинтов: auth уже проверил токен."""
    user = getattr(request, "user", None)
    # Явный raise вместо assert (bandit B101): при python -O assert
    # исчез бы и анонимный запрос прошёл бы как аутентифицированный.
    if user is None or not getattr(user, "is_authenticated", True):
        raise RuntimeError(
            "required_user() на анонимном запросе — цепочка auth не сработала",
        )
    return user  # type: ignore[no-any-return]


def current_token(request: HttpRequest) -> AuthToken | None:
    """Токен из CurrentTokenMiddleware (для logout)."""
    token = getattr(request, "auth_token", None)
    if token is None:
        return None
    return token  # type: ignore[no-any-return]


def unset_to_none(value: T | msgspec.UnsetType) -> T | None:
    """msgspec.UNSET -> None; значение -> как есть."""
    if isinstance(value, msgspec.UnsetType):
        return None
    return value
