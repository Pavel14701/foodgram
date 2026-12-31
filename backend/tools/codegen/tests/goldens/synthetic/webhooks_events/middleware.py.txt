"""Автогенерируется contract-codegen - не править руками."""

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from api.generated.runtime import RUNTIME

AUTH_TOKEN_ATTR = "auth_token"


class CurrentTokenMiddleware:
    """Кладёт в request.<AUTH_TOKEN_ATTR> текущий AuthToken (или None)."""

    def __init__(
        self,
        get_response: Callable[[HttpRequest], HttpResponse],
    ) -> None:
        self._get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        """Резолвит токен один раз на запрос."""
        raw = request.META.get("HTTP_AUTHORIZATION")
        setattr(request, AUTH_TOKEN_ATTR, None)
        request.auth_header_present = raw is not None
        if raw is not None:
            user, token = RUNTIME.find_user_by_token(raw)
            setattr(request, AUTH_TOKEN_ATTR, token)
            if user is not None:
                # Токен аутентифицирован: request.user несёт пользователя
                # токена (access-лог и docs_access читают request.user ниже
                # по цепочке). Без токена остаётся сессионный пользователь.
                request.user = user
        return self._get_response(request)
