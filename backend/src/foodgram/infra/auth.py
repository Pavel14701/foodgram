"""Поиск пользователя по токену Authorization: Token <key>."""

from foodgram.models import AuthToken, User, hash_token


def find_user_by_token(
    raw: str | None,
) -> tuple[User | None, AuthToken | None]:
    """Возвращает (user, token); (None, None) если заголовка/токена нет."""
    if not raw:
        return None, None
    scheme, _, raw_key = raw.partition(" ")
    if not raw_key or scheme != "Token":
        return None, None
    token: AuthToken | None = (
        AuthToken.objects.select_related("user")
        .filter(key=hash_token(raw_key))
        .first()
    )
    if token is None or not token.is_active:
        # Неактивный пользователь или истёкший токен = не аутентифицирован
        return None, None
    return token.user, token
