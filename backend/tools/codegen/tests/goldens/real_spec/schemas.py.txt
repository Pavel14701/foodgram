"""Автогенерируется contract-codegen - не править руками."""

from typing import Annotated, Final, Literal, final

import msgspec

_AVATARIN_AVATAR_KEY_MAX_LENGTH_100: Final = 100
_AVATARIN_AVATAR_KEY_MIN_LENGTH_1: Final = 1
_AVATARIN_AVATAR_KEY_PATTERN: Final = (
    "^avatars/[1-9][0-9]*/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a"
    "-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(png|jpe?g|webp|g"
    "if|avif)$"
)
_EMAILCONFIRMIN_TOKEN_MAX_LENGTH_256: Final = 256
_EMAILCONFIRMIN_TOKEN_MIN_LENGTH_1: Final = 1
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
_RECIPEBLOCKINPUT_ITEMS_ITEM_MAX_LENGTH_200: Final = 200
_RECIPEBLOCKINPUT_ITEMS_ITEM_MIN_LENGTH_1: Final = 1
_RECIPEBLOCKINPUT_ITEMS_ITEM_PATTERN: Final = (
    "^recipes/[1-9][0-9]*/attachments/[0-9a-f]{8}-[0-9a"
    "-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(png|"
    "jpe?g|webp|avif|mp4|webm)$"
)
_RECIPEBLOCKOUT_ORDER_GE_0: Final = 0
_RECIPECREATEIN_BLOCKS_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_COOKING_TIME_GE_1: Final = 1
_RECIPECREATEIN_IMAGE_KEY_MAX_LENGTH_100: Final = 100
_RECIPECREATEIN_IMAGE_KEY_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_IMAGE_KEY_PATTERN: Final = (
    "^recipes/[1-9][0-9]*/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a"
    "-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(png|jpe?g|webp|g"
    "if|avif)$"
)
_RECIPECREATEIN_INGREDIENTS_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_NAME_MAX_LENGTH_100: Final = 100
_RECIPECREATEIN_NAME_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_TAGS_ITEM_MIN_LENGTH_1: Final = 1
_RECIPECREATEIN_TAGS_MIN_LENGTH_1: Final = 1
_RECIPEGALLERYITEMOUT_ORDER_GE_0: Final = 0
_RECIPEINGREDIENTALTERNATIVEOUT_AMOUNT_GE_1: Final = 1
_RECIPEINGREDIENTINPUT_AMOUNT_GE_1: Final = 1
_RECIPEINGREDIENTINPUT_ID_GE_1: Final = 1
_RECIPEINGREDIENTOUT_AMOUNT_GE_1: Final = 1
_RECIPELISTOUT_COOKING_TIME_GE_1: Final = 1
_RECIPEOUT_COOKING_TIME_GE_1: Final = 1
_RECIPESHORTOUT_COOKING_TIME_GE_1: Final = 1
_RECIPEUPDATEIN_TAGS_ITEM_MIN_LENGTH_1: Final = 1
_RESENDEMAILCONFIRMIN_EMAIL_MAX_LENGTH_254: Final = 254
_RESETPASSWORDCONFIRMIN_NEW_PASSWORD_MAX_LENGTH_128: Final = 128
_RESETPASSWORDCONFIRMIN_NEW_PASSWORD_MIN_LENGTH_8: Final = 8
_RESETPASSWORDCONFIRMIN_TOKEN_MAX_LENGTH_256: Final = 256
_RESETPASSWORDCONFIRMIN_TOKEN_MIN_LENGTH_1: Final = 1
_RESETPASSWORDIN_EMAIL_MAX_LENGTH_254: Final = 254
_TAGCREATEIN_NAME_MAX_LENGTH_64: Final = 64
_TAGCREATEIN_NAME_MIN_LENGTH_1: Final = 1
_UNSUBSCRIBEIN_TOKEN_MAX_LENGTH_512: Final = 512
_UNSUBSCRIBEIN_TOKEN_MIN_LENGTH_1: Final = 1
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
    """Данные регистрации (email, пароль, username, имя, фамилия)."""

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
    """Смена пароля (текущий и новый)."""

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
    """Email для запроса сброса пароля (письмо со ссылкой)."""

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
class UserUpdateIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Частичное обновление личного профиля (PATCH /api/v1/users/me/).

    mailouts_enabled - согласие на массовые рассылки; выключить рассылки можно
    и ссылкой из письма ({BASE_URL}/unsubscribe?token=...). Неизвестное поле
    даёт 400 (ErrorModel).
    """

    mailouts_enabled: bool | msgspec.UnsetType = msgspec.UNSET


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
    """Личный профиль (с email).

    Возвращается только /api/v1/users/me/, registerUser и updateAvatar.
    email_confirmed - подтверждён ли email ссылкой из письма; mailouts_enabled
    - согласие на массовые рассылки (транзакционные письма, подтверждение и
    сброс пароля, отправляются независимо от него).
    """

    id: int
    email: Annotated[
        str, msgspec.Meta(max_length=_USERPRIVATEOUT_EMAIL_MAX_LENGTH_254)
    ]
    username: str
    first_name: str
    last_name: str
    is_subscribed: bool
    email_confirmed: bool
    mailouts_enabled: bool
    avatar: str | None


@final
class EmailConfirmIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Одноразовый токен подтверждения email из письма.

    Ссылка в письме ведёт на {BASE_URL}/email-confirm?token=... Повторный
    переход, просрочка (EMAIL_CONFIRM_TTL_MINUTES) и токен от ссылки другого
    типа дают один и тот же 400 без деталей.
    """

    token: Annotated[
        str,
        msgspec.Meta(
            min_length=_EMAILCONFIRMIN_TOKEN_MIN_LENGTH_1,
            max_length=_EMAILCONFIRMIN_TOKEN_MAX_LENGTH_256,
        ),
    ]


@final
class ResendEmailConfirmIn(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Email для повторной отправки письма подтверждения.

    Ответ всегда 204: существование учётной записи не раскрывается. 429
    означает, что превышен лимит повторных отправок с одного email
    (AUTH_THROTTLE_RESEND_*).
    """

    email: Annotated[
        str,
        msgspec.Meta(max_length=_RESENDEMAILCONFIRMIN_EMAIL_MAX_LENGTH_254),
    ]


@final
class ResetPasswordConfirmIn(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Установка нового пароля по ссылке из письма.

    Токен берётся из ссылки {BASE_URL}/reset-password/confirm?token=..., он
    одноразовый (срок жизни EMAIL_RESET_TTL_MINUTES); после успеха все токены
    авторизации пользователя отзываются (выход на всех устройствах).
    Ограничения new_password те же, что в PasswordChangeIn.
    """

    token: Annotated[
        str,
        msgspec.Meta(
            min_length=_RESETPASSWORDCONFIRMIN_TOKEN_MIN_LENGTH_1,
            max_length=_RESETPASSWORDCONFIRMIN_TOKEN_MAX_LENGTH_256,
        ),
    ]
    new_password: Annotated[
        str,
        msgspec.Meta(
            min_length=_RESETPASSWORDCONFIRMIN_NEW_PASSWORD_MIN_LENGTH_8,
            max_length=_RESETPASSWORDCONFIRMIN_NEW_PASSWORD_MAX_LENGTH_128,
        ),
    ]


@final
class UnsubscribeIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Токен отписки из ссылки рассылки ({BASE_URL}/unsubscribe?token=...).

    Значение подписано и не имеет срока жизни; ответ всегда 204, валидность
    токена не раскрывается (мусорный или поддельный токен тоже даёт 204).
    """

    token: Annotated[
        str,
        msgspec.Meta(
            min_length=_UNSUBSCRIBEIN_TOKEN_MIN_LENGTH_1,
            max_length=_UNSUBSCRIBEIN_TOKEN_MAX_LENGTH_512,
        ),
    ]


@final
class TagOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Тег рецепта."""

    id: int
    name: str
    slug: str


@final
class TagCreateIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Данные для создания тега.

    Запрос POST /api/v1/tags/, только для авторизованных. Get-or-create: если
    тег с таким name уже есть (сравнение без учёта регистра), возвращается
    существующий (201). slug генерирует бэкенд: транслит имени; при пустом или
    занятом slug добавляется суффикс uuid4.hex[:8].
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

    POST /api/v1/ingredients/ (только авторизованные), get-or-create: если
    ингредиент с таким именем уже есть (сравнение без учёта регистра),
    возвращается существующий (201), иначе создаётся новый (created_by равен
    автору запроса).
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
class RecipeBlockInput(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Блок контента рецепта в теле запроса (создание/обновление).

    Обязательные поля определяются значением kind: - kind=text: обязателен text
    (markdown, непустой); - kind=image и kind=video: обязателен upload_key
    (object_key из POST /api/v1/uploads/presign/, purpose=recipe_attachment); -
    kind=video_link: обязателен url со схемой https; - kind=gallery: обязателен
    непустой items (upload_key изображений); layout задаёт вариант показа
    (normal, strip, carousel, collage). Несоответствие между kind и остальными
    полями даёт 400 с ErrorDetail.loc = ["blocks"]; чужой префикс upload_key
    даёт 403; объекта нет в хранилище, 400. Порядок массива blocks задаёт
    порядок блоков (order начинается с 0).
    """

    kind: Literal["text", "image", "video", "video_link", "gallery"]
    layout: (
        Literal[
            "normal",
            "wide",
            "float_left",
            "float_right",
            "strip",
            "carousel",
            "collage",
        ]
        | msgspec.UnsetType
    ) = msgspec.UNSET
    text: str | msgspec.UnsetType = msgspec.UNSET
    upload_key: str | msgspec.UnsetType = msgspec.UNSET
    url: str | msgspec.UnsetType = msgspec.UNSET
    items: (
        list[
            Annotated[
                str,
                msgspec.Meta(
                    min_length=_RECIPEBLOCKINPUT_ITEMS_ITEM_MIN_LENGTH_1,
                    max_length=_RECIPEBLOCKINPUT_ITEMS_ITEM_MAX_LENGTH_200,
                    pattern=_RECIPEBLOCKINPUT_ITEMS_ITEM_PATTERN,
                ),
            ]
        ]
        | msgspec.UnsetType
    ) = msgspec.UNSET


@final
class RecipeGalleryItemOut(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Изображение внутри gallery-блока рецепта."""

    id: int
    url: str
    order: Annotated[int, msgspec.Meta(ge=_RECIPEGALLERYITEMOUT_ORDER_GE_0)]


@final
class RecipeShortOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Компактная форма рецепта для списков (подписки, срез recipes_limit).

    Не содержит is_favorited, is_in_shopping_cart, ingredients и text. Для
    отображения состояния карточки фронт делает отдельный запрос к GET
    /api/v1/recipes/{recipe_id}/.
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

    alternatives содержит остальные строки той же группы (взаимозаменяемые
    альтернативы «или то, или то»); для обычного ингредиента список пустой.
    """

    id: int
    name: str
    measurement_unit: str
    amount: Annotated[int, msgspec.Meta(ge=_RECIPEINGREDIENTOUT_AMOUNT_GE_1)]
    alternatives: list[RecipeIngredientAlternativeOut]


@final
class RecipeBlockOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Блок контента рецепта в ответе.

    Отдаётся только в детальном просмотре (GET /api/v1/recipes/{recipe_id}/) и
    в ответах создания, обновления, добавления в избранное и корзину; в списке
    рецептов блоков нет. Поля зависят от kind: у text приходит text; у image,
    video и video_link приходит url (для image и video это публичный URL
    объекта в хранилище, для video_link сама ссылка); у gallery приходят items
    (изображения блока) и layout (вариант показа галереи).
    """

    id: int
    kind: Literal["text", "image", "video", "video_link", "gallery"]
    order: Annotated[int, msgspec.Meta(ge=_RECIPEBLOCKOUT_ORDER_GE_0)]
    layout: (
        Literal[
            "normal",
            "wide",
            "float_left",
            "float_right",
            "strip",
            "carousel",
            "collage",
        ]
        | msgspec.UnsetType
    ) = msgspec.UNSET
    text: str | msgspec.UnsetType = msgspec.UNSET
    url: str | msgspec.UnsetType = msgspec.UNSET
    items: list[RecipeGalleryItemOut] | msgspec.UnsetType = msgspec.UNSET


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
    ingredients: Annotated[
        list[RecipeIngredientInput],
        msgspec.Meta(min_length=_RECIPECREATEIN_INGREDIENTS_MIN_LENGTH_1),
    ]
    blocks: Annotated[
        list[RecipeBlockInput],
        msgspec.Meta(min_length=_RECIPECREATEIN_BLOCKS_MIN_LENGTH_1),
    ]


@final
class RecipeUpdateIn(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """PATCH меняет только переданные поля.

    Значения null запрещены (nullable не указан): чтобы очистить поле, просто
    не включайте его в JSON. Пустой объект {} ничего не меняет и возвращает
    текущий рецепт.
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
    ingredients: list[RecipeIngredientInput] | msgspec.UnsetType = (
        msgspec.UNSET
    )
    blocks: list[RecipeBlockInput] | msgspec.UnsetType = msgspec.UNSET


@final
class RecipeOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Полное представление рецепта.

    Возвращается в детальном просмотре и в ответах создания, обновления,
    добавления в избранное и корзину; содержит blocks (блоки контента). В
    списке рецептов отдаётся RecipeListOut, без блоков. text -
    денормализованное превью: бэкенд склеивает тексты text-блоков пустой
    строкой.
    """

    id: int
    name: str
    image: str
    text: str
    cooking_time: Annotated[int, msgspec.Meta(ge=_RECIPEOUT_COOKING_TIME_GE_1)]
    tags: list[TagOut]
    author: UserPublicOut
    ingredients: list[RecipeIngredientOut]
    blocks: list[RecipeBlockOut]
    is_favorited: bool
    is_in_shopping_cart: bool


@final
class RecipeListOut(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Рецепт в списке (listRecipes).

    То же, что RecipeOut, но без blocks: блоки контента отдаются только в
    детальном просмотре (GET /api/v1/recipes/{recipe_id}/). text -
    денормализованное превью.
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
