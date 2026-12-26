"""Generic header-token authorization (``Authorization: Token <key>``).

Framework-level runtime glue (the only non-generated auth code in the project):
one class with a required/optional policy; specific values — header name,
scheme name (from the contract spec), prefix, token model — are passed in by
generated singletons (``api/generated/auth.py``).
"""

from typing import TYPE_CHECKING, Any, Self

from dmr.exceptions import NotAuthenticatedError
from dmr.security.token.auth.header import HeaderTokenSyncAuth
from dmr.security.token.token import TokenLikeSync

if TYPE_CHECKING:
    from dmr.controller import Controller
    from dmr.endpoint import Endpoint
    from dmr.serializer import BaseSerializer


class TokenAuth(HeaderTokenSyncAuth):
    """Header-токен: валидный токен обязателен или аноним разрешён.

    ``required=True`` — нет заголовка тоже 401; ``required=False`` —
    аноним проходит, невалидный токен — 401.
    """

    def __init__(
        self,
        *,
        required: bool,
        header_name: str,
        prefix: str,
        security_scheme_name: str,
        token_model: type[TokenLikeSync[Any]],
    ) -> None:
        super().__init__(
            header_name=header_name,
            prefix=prefix,
            www_authenticate=True,
            security_scheme_name=security_scheme_name,
        )
        self.required = required
        self._token_model_cls = token_model

    @property
    def token_model(self) -> type[TokenLikeSync[Any]]:
        return self._token_model_cls

    def __call__(
        self,
        endpoint: Endpoint,
        controller: Controller[BaseSerializer],
    ) -> Self:
        raw_token = self.get_raw_token(controller.request)
        if raw_token is None:
            if self.required:
                raise NotAuthenticatedError
            # Anonymous access is allowed: the contract requires 200,
            # is_subscribed/is_favorited/is_in_shopping_cart = false.
            return self
        self.authenticate(controller.request, raw_token)
        return self
