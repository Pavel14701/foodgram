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
_INGREDIENTCREATEIN_MEASUREMENT_UNIT_MAX_LENGTH_64: Final = 64
_INGREDIENTCREATEIN_MEASUREMENT_UNIT_MIN_LENGTH_1: Final = 1
_INGREDIENTCREATEIN_NAME_MAX_LENGTH_128: Final = 128
_INGREDIENTCREATEIN_NAME_MIN_LENGTH_1: Final = 1
_LOGININ_EMAIL_MAX_LENGTH_254: Final = 254
_PASSWORDCHANGEIN_NEW_PASSWORD_MAX_LENGTH_128: Final = 128
_PASSWORDCHANGEIN_NEW_PASSWORD_MIN_LENGTH_8: Final = 8
_PRESIGNUPLOADIN_SIZE_BYTES_GE_1: Final = 1
_PRESIGNUPLOADIN_SIZE_BYTES_LE_104857600: Final = 104857600
_PRESIGNUPLOADOUT_EXPIRES_IN_GE_60: Final = 60
_PRESIGNUPLOADOUT_EXPIRES_IN_LE_3600: Final = 3600
_PRESIGNUPLOADOUT_OBJECT_KEY_MIN_LENGTH_1: Final = 1
_PRESIGNUPLOADOUT_OBJECT_KEY_PATTERN: Final = (
    "^(recipes|avatars)/[1-9][0-9]*/(attachments/)?[0-9"
    "a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-"
    "f]{12}\\.(png|jpe?g|webp|gif|avif|mp4|webm)$"
)
_RECIPEATTACHMENTOUT_ORDER_GE_0: Final = 0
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
_RECIPEINGREDIENTALTERNATIVEOUT_AMOUNT_GE_1: Final = 1
_RECIPEINGREDIENTINPUT_AMOUNT_GE_1: Final = 1
_RECIPEINGREDIENTINPUT_ID_GE_1: Final = 1
_RECIPEINGREDIENTOUT_AMOUNT_GE_1: Final = 1
_RECIPELISTOUT_COOKING_TIME_GE_1: Final = 1
_RECIPEOUT_COOKING_TIME_GE_1: Final = 1
_RECIPESHORTOUT_COOKING_TIME_GE_1: Final = 1
_RECIPEUPDATEIN_TAGS_ITEM_MIN_LENGTH_1: Final = 1
_RESETPASSWORDIN_EMAIL_MAX_LENGTH_254: Final = 254
_TAGCREATEIN_NAME_MAX_LENGTH_64: Final = 64
_TAGCREATEIN_NAME_MIN_LENGTH_1: Final = 1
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
class TagCreateIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Данные для создания тега (POST /api/tags/ — только для авторизованных).

    Get-or-create: тег с таким name (case-insensitive) уже есть — возвращается
    существующий (201). slug генерирует бэкенд: транслит имени; пустой/занятый
    slug — суффикс uuid4.hex[:8].
    """

    name: Annotated[
        str,
        msgspec.Meta(
            min_length=_TAGCREATEIN_NAME_MIN_LENGTH_1,
            max_length=_TAGCREATEIN_NAME_MAX_LENGTH_64,
        ),
    ]


@final
class IngredientOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Ингредиент справочника."""

    id: int
    name: str
    measurement_unit: str


@final
class IngredientCreateIn(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Создание ингредиента.

    POST /api/ingredients/ (только авторизованные), get-or-create: ингредиент с
    таким именем (сравнение case-insensitive) уже есть — возвращается
    существующий (201), иначе создаётся новый (created_by = автор запроса).
    """

    name: Annotated[
        str,
        msgspec.Meta(
            min_length=_INGREDIENTCREATEIN_NAME_MIN_LENGTH_1,
            max_length=_INGREDIENTCREATEIN_NAME_MAX_LENGTH_128,
        ),
    ]
    measurement_unit: Annotated[
        str,
        msgspec.Meta(
            min_length=_INGREDIENTCREATEIN_MEASUREMENT_UNIT_MIN_LENGTH_1,
            max_length=_INGREDIENTCREATEIN_MEASUREMENT_UNIT_MAX_LENGTH_64,
        ),
    ]


@final
class RecipeIngredientInput(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Ингредиент в теле запроса (id, amount, опционально group)."""

    id: Annotated[int, msgspec.Meta(ge=_RECIPEINGREDIENTINPUT_ID_GE_1)]
    amount: Annotated[int, msgspec.Meta(ge=_RECIPEINGREDIENTINPUT_AMOUNT_GE_1)]
    group: str | msgspec.UnsetType = msgspec.UNSET


@final
class RecipeIngredientAlternativeOut(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Взаимозаменяемая альтернатива ингредиента в рецепте."""

    id: int
    name: str
    measurement_unit: str
    amount: Annotated[
        int, msgspec.Meta(ge=_RECIPEINGREDIENTALTERNATIVEOUT_AMOUNT_GE_1)
    ]


@final
class RecipeAttachmentInput(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Вложение рецепта в теле запроса (создание/обновление).

    kind=image|video → обязателен upload_key (object_key из POST
    /api/uploads/presign/, purpose=recipe_attachment); kind=link → обязателен
    url со схемой https. Нарушение условия → 400 (ErrorDetail.loc =
    ["attachments"]); чужой префикс upload_key → 403; объекта нет в storage →
    400.
    """

    kind: Literal["image", "video", "link"]
    upload_key: str | msgspec.UnsetType = msgspec.UNSET
    url: str | msgspec.UnsetType = msgspec.UNSET


@final
class RecipeAttachmentOut(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Вложение рецепта в ответе.

    Отдаётся ТОЛЬКО в детальном просмотре (GET /api/recipes/{recipe_id}/) и в
    ответах создания/обновления/ favorite/shopping_cart; в списке рецептов
    вложения НЕ отдаются. url для kind=image|video — публичный URL объекта в
    storage; для kind=link — сама ссылка.
    """

    id: int
    kind: Literal["image", "video", "link"]
    url: str
    order: Annotated[int, msgspec.Meta(ge=_RECIPEATTACHMENTOUT_ORDER_GE_0)]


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

    purpose: Literal["recipe_image", "avatar", "recipe_attachment"]
    content_type: Literal[
        "image/png",
        "image/jpeg",
        "image/webp",
        "image/gif",
        "image/avif",
        "video/mp4",
        "video/webm",
    ]
    size_bytes: Annotated[
        int,
        msgspec.Meta(
            ge=_PRESIGNUPLOADIN_SIZE_BYTES_GE_1,
            le=_PRESIGNUPLOADIN_SIZE_BYTES_LE_104857600,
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
class RecipeIngredientOut(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Ингредиент в ответе (с name, measurement_unit и alternatives).

    alternatives — остальные строки той же группы (взаимозаменяемые «или то,
    или то»); пустой список для обычного ингредиента.
    """

    id: int
    name: str
    measurement_unit: str
    amount: Annotated[int, msgspec.Meta(ge=_RECIPEINGREDIENTOUT_AMOUNT_GE_1)]
    alternatives: list[RecipeIngredientAlternativeOut]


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
    attachments: list[RecipeAttachmentInput] | msgspec.UnsetType = (
        msgspec.UNSET
    )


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
    attachments: list[RecipeAttachmentInput] | msgspec.UnsetType = (
        msgspec.UNSET
    )


@final
class RecipeOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Полное представление рецепта.

    Детальный просмотр и ответы создания/обновления/favorite/shopping_cart;
    содержит attachments, в списке рецептов отдаётся RecipeListOut — без них.
    """

    id: int
    name: str
    image: str
    text: str
    cooking_time: Annotated[int, msgspec.Meta(ge=_RECIPEOUT_COOKING_TIME_GE_1)]
    tags: list[TagOut]
    author: UserPublicOut
    ingredients: list[RecipeIngredientOut]
    attachments: list[RecipeAttachmentOut]
    is_favorited: bool
    is_in_shopping_cart: bool


@final
class RecipeListOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Рецепт в списке (listRecipes).

    То же, что RecipeOut, но БЕЗ attachments — вложения отдаются только в
    детальном просмотре (GET /api/recipes/{recipe_id}/).
    """

    id: int
    name: str
    image: str
    text: str
    cooking_time: Annotated[
        int, msgspec.Meta(ge=_RECIPELISTOUT_COOKING_TIME_GE_1)
    ]
    tags: list[TagOut]
    author: UserPublicOut
    ingredients: list[RecipeIngredientOut]
    is_favorited: bool
    is_in_shopping_cart: bool
