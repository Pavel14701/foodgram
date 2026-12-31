"""Автогенерируется contract-codegen - не править руками."""

from http import HTTPStatus
from typing import ClassVar, final

from rest_framework.authentication import (
    BaseAuthentication,
)
from rest_framework.request import Request
from rest_framework.response import Response

from api.generated.auth import token_auth_required
from api.generated.contracts import (
    CatalogServicePort,
    CreatePresignedUploadCommand,
)
from api.generated.runtime import RUNTIME
from api.generated.serializers.uploads import (
    PresignUploadInSerializer,
    PresignUploadOutSerializer,
)
from api.views import ContractViewSet


@final
class UploadsViewSet(ContractViewSet):
    """Операции тега "Uploads" (пути /api/v1/**)."""

    _auth_by_action: ClassVar[dict[str, tuple[BaseAuthentication, ...]]] = {
        "create": (token_auth_required,),
    }

    def create(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/uploads/presign/: Получить presigned PUT URL."""
        serializer = PresignUploadInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        result = RUNTIME.resolve(CatalogServicePort).create_presigned_upload(
            actor=RUNTIME.build_auth_actor(request),
            command=CreatePresignedUploadCommand(
                purpose=payload.purpose,
                content_type=payload.content_type,
                size_bytes=payload.size_bytes,
            ),
        )
        return Response(
            PresignUploadOutSerializer(result).data, status=HTTPStatus.OK
        )
