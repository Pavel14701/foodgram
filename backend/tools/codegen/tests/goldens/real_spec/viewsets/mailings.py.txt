"""Автогенерируется contract-codegen - не править руками."""

from http import HTTPStatus
from typing import ClassVar, final

from rest_framework.authentication import (
    BaseAuthentication,
)
from rest_framework.request import Request
from rest_framework.response import Response

from api.generated.contracts import (
    AuthUsersServicePort,
    UnsubscribeFromMailingsCommand,
)
from api.generated.runtime import RUNTIME
from api.generated.serializers.mailings import (
    UnsubscribeInSerializer,
)
from api.views import ContractViewSet


@final
class MailingsViewSet(ContractViewSet):
    """Операции тега "Mailings" (пути /api/v1/**)."""

    _auth_by_action: ClassVar[dict[str, tuple[BaseAuthentication, ...]]] = {
        "create": (),
    }

    def create(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/mailings/unsubscribe/: Отписаться от рассылок."""
        serializer = UnsubscribeInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        RUNTIME.resolve(AuthUsersServicePort).unsubscribe_from_mailings(
            command=UnsubscribeFromMailingsCommand(token=payload.token)
        )
        return Response(status=HTTPStatus.NO_CONTENT)
