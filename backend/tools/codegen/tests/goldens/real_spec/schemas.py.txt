"""Автогенерируется codegen.py — не править руками."""

from typing import Annotated, Final, Literal, final

import msgspec

_AVATARIN_AVATAR_KEY_MAX_LENGTH_100: Final = 100
_AVATARIN_AVATAR_KEY_MIN_LENGTH_1: Final = 1
_AVATARIN_AVATAR_KEY_PATTERN: Final = (
    "^avatars/[1-9][0-9]*/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a"
    "-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(png|jpe?g|webp|g"
    "if)$"
)
_LOGININ_EMAIL_MAX_LENGTH_254: Final = 254
_PASSWORDCHANGEIN_NEW_PASSWORD_MAX_LENGTH_128: Final = 128
_PASSWORDCHANGEIN_NEW_PASSWORD_MIN_LENGTH_8: Final = 8
_PRESIGNUPLOADIN_SIZE_BYTES_GE_1: Final = 1
_PRESIGNUPLOADIN_SIZE_BYTES_LE_10485760: Final = 10485760
_PRESIGNUPLOADOUT_EXPIRES_IN_GE_60: Final = 60
_PRESIGNUPLOADOUT_EXPIRES_IN_LE_3600: Final = 3600
_PRESIGNUPLOADOUT_OBJECT_KEY_MIN_LENGTH_1: Final = 1
_PRESIGNUPLOADOUT_OBJECT_KEY_PATTERN: Final = (
    "^(recipes|avatars)/[1-9][0-9]*/[0-9a-f]{8}-[0-9a-f"
    "]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(png|jp"
    "e?g|webp|gif)$"
)
_RECIPECREATEIN_COOKING_TIME_GE_1: Final = 1
_RECIPECREATEIN_IMAGE_KEY_MAX_LENGTH_100: Final = 100
_RECIPECREATEIN_IMAGE_KEY_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_IMAGE_KEY_PATTERN: Final = (
    "^recipes/[1-9][0-9]*/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a"
    "-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(png|jpe?g|webp|g"
    "if)$"
)
_RECIPECREATEIN_INGREDIENTS_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_NAME_MAX_LENGTH_100: Final = 100
_RECIPECREATEIN_NAME_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_TAGS_ITEM_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_TAGS_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_TEXT_MIN_LENGTH_1: Final = 1
_RECIPEINGREDIENTINPUT_AMOUNT_GE_1: Final = 1
_RECIPEINGREDIENTINPUT_ID_GE_1: Final = 1
_RECIPEINGREDIENTOUT_AMOUNT_GE_1: Final = 1
_RECIPEOUT_COOKING_TIME_GE_1: Final = 1
_RECIPESHORTOUT_COOKING_TIME_GE_1: Final = 1
_RECIPEUPDATEIN_TAGS_ITEM_MIN_LENGTH_1: Final = 1
_RESETPASSWORDIN_EMAIL_MAX_LENGTH_254: Final = 254
_USERCREATEIN_EMAIL_MAX_LENGTH_254: Final = 254
_USERCREATEIN_FIRST_NAME_MAX_LENGTH_150: Final = 150
_USERCREATEIN_LAST_NAME_MAX_LENGTH_150: Final = 150
_USERCREATEIN_PASSWORD_MAX_LENGTH_128: Final = 128
_USERCREATEIN_PASSWORD_MIN_LENGTH_8: Final = 8
_USERCREATEIN_USERNAME_MAX_LENGTH_150: Final = 150
_USERCREATEIN_USERNAME_MIN_LENGTH_1: Final = 1
_USERPRIVATEOUT_EMAIL_MAX_LENGTH_254: Final = 254
_USERWITHRECIPESPUBLICOUT_RECIPES_COUNT_GE_0: Final = 0


@final
class LinkOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Канонический URL страницы рецепта."""

    link: str


@final
class LoginIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Email и пароль для входа."""

    email: Annotated[
        str, msgspec.Meta(max_length=_LOGININ_EMAIL_MAX_LENGTH_254)
    ]
    password: str


@final
class TokenLoginOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Токен, выданный после успешного входа."""

    auth_token: str


@final
class UserCreateIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Данные регистрации — email, пароль, username, имя, фамилия."""

    email: Annotated[
        str, msgspec.Meta(max_length=_USERCREATEIN_EMAIL_MAX_LENGTH_254)
    ]
    password: Annotated[
        str,
        msgspec.Meta(
            min_length=_USERCREATEIN_PASSWORD_MIN_LENGTH_8,
            max_length=_USERCREATEIN_PASSWORD_MAX_LENGTH_128,
        ),
    ]
    username: Annotated[
        str,
        msgspec.Meta(
            min_length=_USERCREATEIN_USERNAME_MIN_LENGTH_1,
            max_length=_USERCREATEIN_USERNAME_MAX_LENGTH_150,
            pattern="^[\\w.@+-]+$",
        ),
    ]
    first_name: Annotated[
        str, msgspec.Meta(max_length=_USERCREATEIN_FIRST_NAME_MAX_LENGTH_150)
    ]
    last_name: Annotated[
        str, msgspec.Meta(max_length=_USERCREATEIN_LAST_NAME_MAX_LENGTH_150)
    ]


@final
class PasswordChangeIn(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Смена пароля — текущий и новый."""

    current_password: str
    new_password: Annotated[
        str,
        msgspec.Meta(
            min_length=_PASSWORDCHANGEIN_NEW_PASSWORD_MIN_LENGTH_8,
            max_length=_PASSWORDCHANGEIN_NEW_PASSWORD_MAX_LENGTH_128,
        ),
    ]


@final
class ResetPasswordIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Email для запроса сброса пароля (no-op без SMTP)."""

    email: Annotated[
        str, msgspec.Meta(max_length=_RESETPASSWORDIN_EMAIL_MAX_LENGTH_254)
    ]


@final
class AvatarIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Запрос на обновление аватара по object_key из presign."""

    avatar_key: Annotated[
        str,
        msgspec.Meta(
            min_length=_AVATARIN_AVATAR_KEY_MIN_LENGTH_1,
            max_length=_AVATARIN_AVATAR_KEY_MAX_LENGTH_100,
            pattern=_AVATARIN_AVATAR_KEY_PATTERN,
        ),
    ]


@final
class UserPublicOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Публичный профиль (без email).

    Используется в author рецепта и списках.
    """

    id: int
    username: str
    first_name: str
    last_name: str
    is_subscribed: bool
    avatar: str | None


@final
class UserPrivateOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Приватный профиль (с email).

    Только для /api/users/me/, registerUser и updateAvatar.
    """

    id: int
    email: Annotated[
        str, msgspec.Meta(max_length=_USERPRIVATEOUT_EMAIL_MAX_LENGTH_254)
    ]
    username: str
    first_name: str
    last_name: str
    is_subscribed: bool
    avatar: str | None


@final
class TagOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Тег рецепта."""

    id: int
    name: str
    slug: str


@final
class IngredientOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Ингредиент справочника."""

    id: int
    name: str
    measurement_unit: str


@final
class RecipeIngredientInput(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Ингредиент в теле запроса (id, amount)."""

    id: Annotated[int, msgspec.Meta(ge=_RECIPEINGREDIENTINPUT_ID_GE_1)]
    amount: Annotated[int, msgspec.Meta(ge=_RECIPEINGREDIENTINPUT_AMOUNT_GE_1)]


@final
class RecipeIngredientOut(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Ингредиент в ответе (с name и measurement_unit)."""

    id: int
    name: str
    measurement_unit: str
    amount: Annotated[int, msgspec.Meta(ge=_RECIPEINGREDIENTOUT_AMOUNT_GE_1)]


@final
class RecipeShortOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Компактная форма рецепта для списков (подписки, recipes_limit).

    НЕ содержит is_favorited/is_in_shopping_cart и не содержит
    ingredients/text. Для отображения состояния карточки фронт делает отдельный
    запрос к GET /api/recipes/{recipe_id}/.
    """

    id: int
    name: str
    image: str
    cooking_time: Annotated[
        int, msgspec.Meta(ge=_RECIPESHORTOUT_COOKING_TIME_GE_1)
    ]


@final
class PresignUploadIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Запрос presigned PUT URL для загрузки файла."""

    purpose: Literal["recipe_image", "avatar"]
    content_type: Literal["image/png", "image/jpeg", "image/webp", "image/gif"]
    size_bytes: Annotated[
        int,
        msgspec.Meta(
            ge=_PRESIGNUPLOADIN_SIZE_BYTES_GE_1,
            le=_PRESIGNUPLOADIN_SIZE_BYTES_LE_10485760,
        ),
    ]


@final
class PresignUploadOut(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Presigned URL и метаданные объекта."""

    upload_url: str
    object_key: Annotated[
        str,
        msgspec.Meta(
            min_length=_PRESIGNUPLOADOUT_OBJECT_KEY_MIN_LENGTH_1,
            pattern=_PRESIGNUPLOADOUT_OBJECT_KEY_PATTERN,
        ),
    ]
    public_url: str
    expires_in: Annotated[
        int,
        msgspec.Meta(
            ge=_PRESIGNUPLOADOUT_EXPIRES_IN_GE_60,
            le=_PRESIGNUPLOADOUT_EXPIRES_IN_LE_3600,
        ),
    ]


@final
class UserWithRecipesPublicOut(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Автор с первыми recipes_limit рецептами."""

    id: int
    username: str
    first_name: str
    last_name: str
    is_subscribed: bool
    avatar: str | None
    recipes: list[RecipeShortOut]
    recipes_count: Annotated[
        int, msgspec.Meta(ge=_USERWITHRECIPESPUBLICOUT_RECIPES_COUNT_GE_0)
    ]


@final
class RecipeOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Полное представление рецепта."""

    id: int
    name: str
    image: str
    text: str
    cooking_time: Annotated[int, msgspec.Meta(ge=_RECIPEOUT_COOKING_TIME_GE_1)]
    tags: list[TagOut]
    author: UserPublicOut
    ingredients: list[RecipeIngredientOut]
    is_favorited: bool
    is_in_shopping_cart: bool


@final
class RecipeCreateIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Данные для создания рецепта."""

    name: Annotated[
        str,
        msgspec.Meta(
            min_length=_RECIPECREATEIN_NAME_MIN_LENGTH_1,
            max_length=_RECIPECREATEIN_NAME_MAX_LENGTH_100,
        ),
    ]
    image_key: Annotated[
        str,
        msgspec.Meta(
            min_length=_RECIPECREATEIN_IMAGE_KEY_MIN_LENGTH_1,
            max_length=_RECIPECREATEIN_IMAGE_KEY_MAX_LENGTH_100,
            pattern=_RECIPECREATEIN_IMAGE_KEY_PATTERN,
        ),
    ]
    tags: Annotated[
        list[
            Annotated[
                str,
                msgspec.Meta(
                    min_length=_RECIPECREATEIN_TAGS_ITEM_MIN_LENGTH_1,
                    pattern="^[a-z0-9-]+$",
                ),
            ]
        ],
        msgspec.Meta(min_length=_RECIPECREATEIN_TAGS_MIN_LENGTH_1),
    ]
    cooking_time: Annotated[
        int, msgspec.Meta(ge=_RECIPECREATEIN_COOKING_TIME_GE_1)
    ]
    text: Annotated[
        str, msgspec.Meta(min_length=_RECIPECREATEIN_TEXT_MIN_LENGTH_1)
    ]
    ingredients: Annotated[
        list[RecipeIngredientInput],
        msgspec.Meta(min_length=_RECIPECREATEIN_INGREDIENTS_MIN_LENGTH_1),
    ]


@final
class RecipeUpdateIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """PATCH: только переданные поля.

    null-значения запрещены (nullable не указан) — чтобы «очистить» поле,
    просто не включайте его в JSON. Пустой `{}` — no-op, возвращает текущий
    рецепт.
    """

    name: str | msgspec.UnsetType = msgspec.UNSET
    image_key: str | msgspec.UnsetType = msgspec.UNSET
    tags: (
        list[
            Annotated[
                str,
                msgspec.Meta(
                    min_length=_RECIPEUPDATEIN_TAGS_ITEM_MIN_LENGTH_1,
                    pattern="^[a-z0-9-]+$",
                ),
            ]
        ]
        | msgspec.UnsetType
    ) = msgspec.UNSET
    cooking_time: int | msgspec.UnsetType = msgspec.UNSET
    text: str | msgspec.UnsetType = msgspec.UNSET
    ingredients: list[RecipeIngredientInput] | msgspec.UnsetType = (
        msgspec.UNSET
    )
