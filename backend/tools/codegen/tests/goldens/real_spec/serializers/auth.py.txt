"""Автогенерируется contract-codegen - не править руками."""

from typing import final

from rest_framework import serializers

from api.generated.schemas import (
    LoginIn,
)
from api.serialization import (
    OutStructSerializer,
    StrictSerializer,
)


@final
class LoginInSerializer(StrictSerializer):
    """Email и пароль для входа."""

    email = serializers.CharField(allow_blank=True, max_length=254)
    password = serializers.CharField(allow_blank=True)

    def to_struct(self) -> LoginIn:
        """validated_data -> контрактная структура LoginIn."""
        data = self.validated_data
        return LoginIn(
            email=data["email"],
            password=data["password"],
        )


@final
class TokenLoginOutSerializer(OutStructSerializer):
    """Токен, выданный после успешного входа."""

    auth_token = serializers.CharField()
