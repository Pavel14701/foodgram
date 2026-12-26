"""Автогенерируется codegen.py — не править руками."""

from typing import Any

from api.generated.actor import AnonActor, AuthActor
from api.generated.contracts import ControllerRuntime
from api.renderers import RawRenderer
from api.token_auth import TokenAuth
from foodgram.infra.auth import find_user_by_token
from foodgram.infra.di import resolve
from foodgram.models import AuthToken

AUTH_TOKEN_ATTR = "auth_token"


def _token_key(request: Any) -> str | None:
    """Возвращает key текущего AuthToken из request.<AUTH_TOKEN_ATTR>."""
    token = getattr(request, AUTH_TOKEN_ATTR, None)
    key = getattr(token, "key", None)
    return key if isinstance(key, str) else None


def _build_auth_actor(request: Any) -> AuthActor:
    """Требует аутентификации; DMR-декоратор уже отработал auth-гейт."""
    token_key = _token_key(request)
    if token_key is None:
        msg = f"Authenticated request is missing request.{AUTH_TOKEN_ATTR}.key"
        raise RuntimeError(msg)
    return AuthActor(
        user_id=request.user.pk,
        token_key=token_key,
        viewer_id=request.user.pk,
    )


def _build_anon_actor(request: Any) -> AnonActor:
    """Публичная или опционально-авторизованная операция."""
    user = getattr(request, "user", None)
    viewer_id = user.pk if user is not None and user.is_authenticated else None
    return AnonActor(
        viewer_id=viewer_id,
        token_key=_token_key(request),
    )


class _Runtime:
    """Рукописный runtime-слой контроллеров. Поля — статические."""

    resolve = staticmethod(resolve)
    build_auth_actor = staticmethod(_build_auth_actor)
    build_anon_actor = staticmethod(_build_anon_actor)
    raw_renderer = staticmethod(RawRenderer)
    find_user_by_token = staticmethod(find_user_by_token)
    TokenAuth = TokenAuth
    AuthToken = AuthToken


RUNTIME: ControllerRuntime = _Runtime()
