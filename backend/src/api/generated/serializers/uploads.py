"""Автогенерируется contract-codegen - не править руками."""

from typing import Final, final

from rest_framework import serializers

from api.generated.schemas import (
    PresignUploadIn,
)
from api.serialization import (
    OutStructSerializer,
    StrictSerializer,
)

_PRESIGNUPLOADIN_CONTENT_TYPE_CHOICES: Final[tuple[str, ...]] = (
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/gif",
    "image/avif",
    "video/mp4",
    "video/webm",
)
_PRESIGNUPLOADIN_PURPOSE_CHOICES: Final[tuple[str, ...]] = (
    "recipe_image",
    "avatar",
    "recipe_attachment",
)


@final
class PresignUploadInSerializer(StrictSerializer):
    """Запрос presigned PUT URL для загрузки файла."""

    purpose = serializers.ChoiceField(choices=_PRESIGNUPLOADIN_PURPOSE_CHOICES)
    content_type = serializers.ChoiceField(
        choices=_PRESIGNUPLOADIN_CONTENT_TYPE_CHOICES
    )
    size_bytes = serializers.IntegerField(min_value=1, max_value=104857600)

    def to_struct(self) -> PresignUploadIn:
        """validated_data -> контрактная структура PresignUploadIn."""
        data = self.validated_data
        return PresignUploadIn(
            purpose=data["purpose"],
            content_type=data["content_type"],
            size_bytes=data["size_bytes"],
        )


@final
class PresignUploadOutSerializer(OutStructSerializer):
    """Presigned URL и метаданные объекта."""

    upload_url = serializers.CharField()
    object_key = serializers.CharField()
    public_url = serializers.CharField()
    expires_in = serializers.IntegerField()
