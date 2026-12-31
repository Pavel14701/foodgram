"""Автогенерируется contract-codegen - не править руками."""

from http import HTTPStatus
from typing import ClassVar, final

from rest_framework.authentication import (
    BaseAuthentication,
)
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from api.generated.auth import token_auth_required
from api.generated.contracts import (
    AuthUsersServicePort,
    LoginCommand,
)
from api.generated.runtime import RUNTIME
from api.generated.serializers.auth import (
    LoginInSerializer,
    TokenLoginOutSerializer,
)
from api.views import ContractViewSet


@final
class AuthViewSet(ContractViewSet):
    """Операции тега "Auth" (пути /api/v1/**)."""

    _auth_by_action: ClassVar[dict[str, tuple[BaseAuthentication, ...]]] = {
        "login": (),
        "logout": (token_auth_required,),
    }

    @action(detail=False, methods=["POST"], url_path="login")
    def login(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/auth/token/login/: Вход."""
        serializer = LoginInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        result = RUNTIME.resolve(AuthUsersServicePort).login(
            command=LoginCommand(
                email=payload.email, password=payload.password
            ),
        )
        return Response(
            TokenLoginOutSerializer(result).data, status=HTTPStatus.OK
        )

    @action(detail=False, methods=["POST"], url_path="logout")
    def logout(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/auth/token/logout/: Выход."""
        RUNTIME.resolve(AuthUsersServicePort).logout(
            actor=RUNTIME.build_auth_actor(request)
        )
        return Response(status=HTTPStatus.NO_CONTENT)
