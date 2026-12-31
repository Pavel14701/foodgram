"""Header-token аутентификация DRF (``Authorization: Token <key>``).

Транспортная обвязка auth (единственный рукописный auth-код проекта):
один класс с политикой required/optional; конкретные значения -
префикс challenge - передают сгенерированные синглтоны
(api/generated/auth.py). Пользователь и токен ищутся через
foodgram.infra.auth.find_user_by_token (в БД только SHA-256 ключа).
"""

from typing import override

from django.http import HttpRequest
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from foodgram.infra.auth import find_user_by_token
from foodgram.models import AuthToken, User


class TokenAuth(BaseAuthentication):
    """Header-токен: валидный токен обязателен или аноним разрешён.

    ``required=True`` - нет заголовка тоже 401; ``required=False`` -
    аноним проходит, предъявленный токен обязан быть валидным
    (просроченный и чужой дают тот же 401).
    """

    def __init__(self, *, required: bool, prefix: str) -> None:
        self.required = required
        self._prefix = prefix

    @override
    def authenticate(
        self,
        request: Request,
    ) -> tuple[User, AuthToken] | None:
        """(user, token) для валидного токена; None для анонима.

        Отсутствие заголовка: required - 401, optional - аноним.
        Невалидный токен - 401 в обоих режимах; DRF добавит заголовок
        WWW-Authenticate из authenticate_header.
        """
        raw = request.META.get("HTTP_AUTHORIZATION")
        if raw is None:
            if self.required:
                raise AuthenticationFailed("Not authenticated")
            return None
        user, token = find_user_by_token(raw)
        if user is None or token is None:
            raise AuthenticationFailed("Not authenticated")
        return user, token

    @override
    def authenticate_header(self, request: HttpRequest) -> str:
        """RFC 9110 challenge: DRF кладёт его в WWW-Authenticate на 401."""
        del request
        return self._prefix
