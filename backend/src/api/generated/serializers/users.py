"""Автогенерируется contract-codegen - не править руками."""

from typing import Final, final

import msgspec
from rest_framework import serializers

from api.generated.schemas import (
    AvatarIn,
    EmailConfirmIn,
    PasswordChangeIn,
    ResendEmailConfirmIn,
    ResetPasswordConfirmIn,
    ResetPasswordIn,
    UserCreateIn,
    UserUpdateIn,
)
from api.serialization import (
    OutStructSerializer,
    StrictSerializer,
)

_AVATARIN_AVATAR_KEY_PATTERN: Final = (
    "^avatars/[1-9][0-9]*/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a"
    "-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(png|jpe?g|webp|g"
    "if|avif)$"
)


@final
class AvatarInSerializer(StrictSerializer):
    """Запрос на обновление аватара по object_key из presign."""

    avatar_key = serializers.RegexField(
        min_length=1, max_length=100, regex=_AVATARIN_AVATAR_KEY_PATTERN
    )

    def to_struct(self) -> AvatarIn:
        """validated_data -> контрактная структура AvatarIn."""
        data = self.validated_data
        return AvatarIn(
            avatar_key=data["avatar_key"],
        )


@final
class EmailConfirmInSerializer(StrictSerializer):
    """Одноразовый токен подтверждения email из письма.

    Ссылка в письме ведёт на {BASE_URL}/email-confirm?token=... Повторный
    переход, просрочка (EMAIL_CONFIRM_TTL_MINUTES) и токен от ссылки
    другого типа дают один и тот же 400 без деталей.
    """

    token = serializers.CharField(min_length=1, max_length=256)

    def to_struct(self) -> EmailConfirmIn:
        """validated_data -> контрактная структура EmailConfirmIn."""
        data = self.validated_data
        return EmailConfirmIn(
            token=data["token"],
        )


@final
class PasswordChangeInSerializer(StrictSerializer):
    """Смена пароля (текущий и новый)."""

    current_password = serializers.CharField(allow_blank=True)
    new_password = serializers.CharField(min_length=8, max_length=128)

    def to_struct(self) -> PasswordChangeIn:
        """validated_data -> контрактная структура PasswordChangeIn."""
        data = self.validated_data
        return PasswordChangeIn(
            current_password=data["current_password"],
            new_password=data["new_password"],
        )


@final
class RecipeShortOutSerializer(OutStructSerializer):
    """Компактная форма рецепта для списков (подписки, срез recipes_limit).

    Не содержит is_favorited, is_in_shopping_cart, ingredients и text.
    Для отображения состояния карточки фронт делает отдельный запрос к
    GET /api/v1/recipes/{recipe_id}/.
    """

    id = serializers.IntegerField()
    name = serializers.CharField()
    image = serializers.CharField()
    cooking_time = serializers.IntegerField()


@final
class ResendEmailConfirmInSerializer(StrictSerializer):
    """Email для повторной отправки письма подтверждения.

    Ответ всегда 204: существование учётной записи не раскрывается. 429
    означает, что превышен лимит повторных отправок с одного email
    (AUTH_THROTTLE_RESEND_*).
    """

    email = serializers.CharField(allow_blank=True, max_length=254)

    def to_struct(self) -> ResendEmailConfirmIn:
        """validated_data -> контрактная структура ResendEmailConfirmIn."""
        data = self.validated_data
        return ResendEmailConfirmIn(
            email=data["email"],
        )


@final
class ResetPasswordConfirmInSerializer(StrictSerializer):
    """Установка нового пароля по ссылке из письма.

    Токен берётся из ссылки {BASE_URL}/reset-password/confirm?token=...,
    он одноразовый (срок жизни EMAIL_RESET_TTL_MINUTES); после успеха все
    токены авторизации пользователя отзываются (выход на всех
    устройствах). Ограничения new_password те же, что в PasswordChangeIn.
    """

    token = serializers.CharField(min_length=1, max_length=256)
    new_password = serializers.CharField(min_length=8, max_length=128)

    def to_struct(self) -> ResetPasswordConfirmIn:
        """validated_data -> контрактная структура ResetPasswordConfirmIn."""
        data = self.validated_data
        return ResetPasswordConfirmIn(
            token=data["token"],
            new_password=data["new_password"],
        )


@final
class ResetPasswordInSerializer(StrictSerializer):
    """Email для запроса сброса пароля (письмо со ссылкой)."""

    email = serializers.CharField(allow_blank=True, max_length=254)

    def to_struct(self) -> ResetPasswordIn:
        """validated_data -> контрактная структура ResetPasswordIn."""
        data = self.validated_data
        return ResetPasswordIn(
            email=data["email"],
        )


@final
class UserCreateInSerializer(StrictSerializer):
    """Данные регистрации (email, пароль, username, имя, фамилия)."""

    email = serializers.CharField(allow_blank=True, max_length=254)
    password = serializers.CharField(min_length=8, max_length=128)
    username = serializers.RegexField(
        min_length=1, max_length=150, regex="^[\\w.@+-]+$"
    )
    first_name = serializers.CharField(allow_blank=True, max_length=150)
    last_name = serializers.CharField(allow_blank=True, max_length=150)

    def to_struct(self) -> UserCreateIn:
        """validated_data -> контрактная структура UserCreateIn."""
        data = self.validated_data
        return UserCreateIn(
            email=data["email"],
            password=data["password"],
            username=data["username"],
            first_name=data["first_name"],
            last_name=data["last_name"],
        )


@final
class UserPrivateOutSerializer(OutStructSerializer):
    """Личный профиль (с email).

    Возвращается только /api/v1/users/me/, registerUser и updateAvatar.
    email_confirmed - подтверждён ли email ссылкой из письма;
    mailouts_enabled - согласие на массовые рассылки (транзакционные
    письма, подтверждение и сброс пароля, отправляются независимо от
    него).
    """

    id = serializers.IntegerField()
    email = serializers.CharField()
    username = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    is_subscribed = serializers.BooleanField()
    email_confirmed = serializers.BooleanField()
    mailouts_enabled = serializers.BooleanField()
    avatar = serializers.CharField(allow_null=True)


@final
class UserPublicOutSerializer(OutStructSerializer):
    """Публичный профиль (без email).

    Используется в author рецепта и списках.
    """

    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    is_subscribed = serializers.BooleanField()
    avatar = serializers.CharField(allow_null=True)


@final
class UserUpdateInSerializer(StrictSerializer):
    """Частичное обновление личного профиля (PATCH /api/v1/users/me/).

    mailouts_enabled - согласие на массовые рассылки; выключить рассылки
    можно и ссылкой из письма ({BASE_URL}/unsubscribe?token=...).
    Неизвестное поле даёт 400 (ErrorModel).
    """

    mailouts_enabled = serializers.BooleanField(required=False)

    def to_struct(self) -> UserUpdateIn:
        """validated_data -> контрактная структура UserUpdateIn."""
        data = self.validated_data
        return UserUpdateIn(
            mailouts_enabled=data.get("mailouts_enabled", msgspec.UNSET),
        )


@final
class UserWithRecipesPublicOutSerializer(OutStructSerializer):
    """Автор с первыми recipes_limit рецептами."""

    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    is_subscribed = serializers.BooleanField()
    avatar = serializers.CharField(allow_null=True)
    recipes = RecipeShortOutSerializer(many=True)
    recipes_count = serializers.IntegerField()
