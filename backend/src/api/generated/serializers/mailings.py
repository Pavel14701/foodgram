"""Автогенерируется contract-codegen - не править руками."""

from typing import final

from rest_framework import serializers

from api.generated.schemas import (
    UnsubscribeIn,
)
from api.serialization import (
    StrictSerializer,
)


@final
class UnsubscribeInSerializer(StrictSerializer):
    """Токен отписки из ссылки рассылки ({BASE_URL}/unsubscribe?token=...).

    Значение подписано и не имеет срока жизни; ответ всегда 204,
    валидность токена не раскрывается (мусорный или поддельный токен тоже
    даёт 204).
    """

    token = serializers.CharField(min_length=1, max_length=512)

    def to_struct(self) -> UnsubscribeIn:
        """validated_data -> контрактная структура UnsubscribeIn."""
        data = self.validated_data
        return UnsubscribeIn(
            token=data["token"],
        )
