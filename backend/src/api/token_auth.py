"""Header-token аутентификация DRF (``Authorization: Token <key>``).

Транспортная обвязка auth (единственный рукописный auth-код проекта):
один класс с политикой required/optional; конкретные значения -
префикс challenge - передают сгенерированные синглтоны
(api/generated/auth.py). Токен переиспользуется из CurrentTokenMiddleware
(request.auth_token); собственный поиск через foodgram.infra.auth.
find_user_by_token (в БД только SHA-256 ключа) - только fallback на
случай окружения без мидлвари.
"""

from typing import override

from django.http import HttpRequest
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from foodgram.infra.auth import find_user_by_token
from foodgram.models import AuthToken, User

# Имя атрибута request с текущим AuthToken от CurrentTokenMiddleware.
# Обязано совпадать с AUTH_TOKEN_ATTR в api/generated/middleware.py
# и api/generated/runtime.py (файлы сгенерированы; импортировать их
# отсюда нельзя - api/token_auth.py не зависит от api.generated).
AUTH_TOKEN_ATTR = "auth_token"


class _NotResolved:
    """Сентинел "мидлварь не резолвила токен" (атрибута на request нет).

    Отличается от осознанного None: в первом случае TokenAuth ищет
    токен в БД сам (fallback), во втором - сразу 401.
    """


_NOT_RESOLVED = _NotResolved()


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

        Нет заголовка: required даёт 401, optional пропускает анонима.
        Невалидный токен даёт 401 в обоих режимах.
        """
        raw = request.META.get("HTTP_AUTHORIZATION")
        if raw is None:
            if self.required:
                raise AuthenticationFailed("Not authenticated")
            return None
        # DRF Request проксирует неизвестные атрибуты к джанговскому
        # request, поэтому токен, найденный мидлварью, читается отсюда.
        found = getattr(request, AUTH_TOKEN_ATTR, _NOT_RESOLVED)
        if isinstance(found, _NotResolved):
            # Мидлвари нет в цепочке: ищем токен сами, как раньше.
            token = find_user_by_token(raw)[1]
        else:
            # None от мидлвари значит невалидный токен; в базу повторно
            # не ходим, она уже искала.
            token = found
        if token is None:
            raise AuthenticationFailed("Not authenticated")
        # request.user у DRF Request не трогаем: это property, оно вызовет
        # _authenticate() и получится рекурсия. Пользователь уже рядом
        # с токеном: find_user_by_token делает select_related("user").
        return token.user, token

    @override
    def authenticate_header(self, request: HttpRequest) -> str:
        """RFC 9110 challenge: DRF кладёт его в WWW-Authenticate на 401."""
        del request
        return self._prefix
