"""Автогенерируется contract-codegen - не править руками."""

from typing import Final, final

import msgspec
from rest_framework import serializers

from api.generated.schemas import (
    IngredientCreateIn,
    RecipeBlockInput,
    RecipeCreateIn,
    RecipeIngredientInput,
    RecipeUpdateIn,
    TagCreateIn,
)
from api.generated.serializers.users import (
    UserPublicOutSerializer,
)
from api.serialization import (
    OutStructSerializer,
    StrictSerializer,
)

_RECIPECREATEIN_IMAGE_KEY_PATTERN: Final = (
    "^recipes/[1-9][0-9]*/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a"
    "-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(png|jpe?g|webp|g"
    "if|avif)$"
)

_RECIPEBLOCKINPUT_KIND_CHOICES: Final[tuple[str, ...]] = (
    "text",
    "image",
    "video",
    "video_link",
    "gallery",
)


@final
class IngredientCreateInSerializer(StrictSerializer):
    """Создание ингредиента.

    POST /api/v1/ingredients/ (только авторизованные), get-or-create:
    если ингредиент с таким именем уже есть (сравнение без учёта
    регистра), возвращается существующий (201), иначе создаётся новый
    (created_by равен автору запроса).
    """

    name = serializers.CharField(min_length=1, max_length=128)
    measurement_unit = serializers.CharField(min_length=1, max_length=64)

    def to_struct(self) -> IngredientCreateIn:
        """validated_data -> контрактная структура IngredientCreateIn."""
        data = self.validated_data
        return IngredientCreateIn(
            name=data["name"],
            measurement_unit=data["measurement_unit"],
        )


@final
class IngredientOutSerializer(OutStructSerializer):
    """Ингредиент справочника."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    measurement_unit = serializers.CharField()


@final
class RecipeBlockInputSerializer(StrictSerializer):
    """Блок контента рецепта в теле запроса (создание/обновление).

    Обязательные поля определяются значением kind: - kind=text:
    обязателен text (markdown, непустой); - kind=image и kind=video:
    обязателен upload_key (object_key из POST /api/v1/uploads/presign/,
    purpose=recipe_attachment); - kind=video_link: обязателен url со
    схемой https; - kind=gallery: обязателен непустой items (upload_key
    изображений); layout задаёт вариант показа (normal, strip, carousel,
    collage). Несоответствие между kind и остальными полями даёт 400 с
    ErrorDetail.loc = ["blocks"]; чужой префикс upload_key даёт 403;
    объекта нет в хранилище, 400. Порядок массива blocks задаёт порядок
    блоков (order начинается с 0).
    """

    kind = serializers.ChoiceField(choices=_RECIPEBLOCKINPUT_KIND_CHOICES)
    layout = serializers.CharField(required=False, allow_blank=True)
    text = serializers.CharField(required=False, allow_blank=True)
    upload_key = serializers.CharField(required=False, allow_blank=True)
    url = serializers.CharField(required=False, allow_blank=True)
    items = serializers.ListField(
        required=False, child=serializers.CharField(allow_blank=True)
    )

    def to_struct(self) -> RecipeBlockInput:
        """validated_data -> контрактная структура RecipeBlockInput."""
        data = self.validated_data
        return RecipeBlockInput(
            kind=data["kind"],
            layout=data.get("layout", msgspec.UNSET),
            text=data.get("text", msgspec.UNSET),
            upload_key=data.get("upload_key", msgspec.UNSET),
            url=data.get("url", msgspec.UNSET),
            items=data.get("items", msgspec.UNSET),
        )


@final
class RecipeGalleryItemOutSerializer(OutStructSerializer):
    """Изображение внутри gallery-блока рецепта."""

    id = serializers.IntegerField()
    url = serializers.CharField()
    order = serializers.IntegerField()


@final
class RecipeIngredientAlternativeOutSerializer(OutStructSerializer):
    """Взаимозаменяемая альтернатива ингредиента в рецепте."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    measurement_unit = serializers.CharField()
    amount = serializers.IntegerField()


@final
class RecipeIngredientInputSerializer(StrictSerializer):
    """Ингредиент в теле запроса (id, amount, опционально group)."""

    id = serializers.IntegerField(min_value=1)
    amount = serializers.IntegerField(min_value=1)
    group = serializers.CharField(required=False, allow_blank=True)

    def to_struct(self) -> RecipeIngredientInput:
        """validated_data -> контрактная структура RecipeIngredientInput."""
        data = self.validated_data
        return RecipeIngredientInput(
            id=data["id"],
            amount=data["amount"],
            group=data.get("group", msgspec.UNSET),
        )


@final
class TagCreateInSerializer(StrictSerializer):
    """Данные для создания тега.

    Запрос POST /api/v1/tags/, только для авторизованных. Get-or-create:
    если тег с таким name уже есть (сравнение без учёта регистра),
    возвращается существующий (201). slug генерирует бэкенд: транслит
    имени; при пустом или занятом slug добавляется суффикс uuid4.hex[:8].
    """

    name = serializers.CharField(min_length=1, max_length=64)

    def to_struct(self) -> TagCreateIn:
        """validated_data -> контрактная структура TagCreateIn."""
        data = self.validated_data
        return TagCreateIn(
            name=data["name"],
        )


@final
class TagOutSerializer(OutStructSerializer):
    """Тег рецепта."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()


@final
class RecipeBlockOutSerializer(OutStructSerializer):
    """Блок контента рецепта в ответе.

    Отдаётся только в детальном просмотре (GET
    /api/v1/recipes/{recipe_id}/) и в ответах создания, обновления,
    добавления в избранное и корзину; в списке рецептов блоков нет. Поля
    зависят от kind: у text приходит text; у image, video и video_link
    приходит url (для image и video это публичный URL объекта в
    хранилище, для video_link сама ссылка); у gallery приходят items
    (изображения блока) и layout (вариант показа галереи).
    """

    id = serializers.IntegerField()
    kind = serializers.CharField()
    order = serializers.IntegerField()
    layout = serializers.CharField(
        required=False,
    )
    text = serializers.CharField(
        required=False,
    )
    url = serializers.CharField(
        required=False,
    )
    items = RecipeGalleryItemOutSerializer(required=False, many=True)


@final
class RecipeCreateInSerializer(StrictSerializer):
    """Данные для создания рецепта."""

    name = serializers.CharField(min_length=1, max_length=100)
    image_key = serializers.RegexField(
        min_length=1, max_length=100, regex=_RECIPECREATEIN_IMAGE_KEY_PATTERN
    )
    tags = serializers.ListField(
        child=serializers.RegexField(min_length=1, regex="^[a-z0-9-]+$"),
        allow_empty=False,
    )
    cooking_time = serializers.IntegerField(min_value=1)
    ingredients = serializers.ListField(
        child=RecipeIngredientInputSerializer(), allow_empty=False
    )
    blocks = serializers.ListField(
        child=RecipeBlockInputSerializer(), allow_empty=False
    )

    def to_struct(self) -> RecipeCreateIn:
        """validated_data -> контрактная структура RecipeCreateIn."""
        data = self.validated_data
        return RecipeCreateIn(
            name=data["name"],
            image_key=data["image_key"],
            tags=data["tags"],
            cooking_time=data["cooking_time"],
            ingredients=[
                RecipeIngredientInput(**item) for item in data["ingredients"]
            ],
            blocks=[RecipeBlockInput(**item) for item in data["blocks"]],
        )


@final
class RecipeIngredientOutSerializer(OutStructSerializer):
    """Ингредиент в ответе (с name, measurement_unit и alternatives).

    alternatives содержит остальные строки той же группы
    (взаимозаменяемые альтернативы «или то, или то»); для обычного
    ингредиента список пустой.
    """

    id = serializers.IntegerField()
    name = serializers.CharField()
    measurement_unit = serializers.CharField()
    amount = serializers.IntegerField()
    alternatives = RecipeIngredientAlternativeOutSerializer(many=True)


@final
class RecipeUpdateInSerializer(StrictSerializer):
    """PATCH меняет только переданные поля.

    Значения null запрещены (nullable не указан): чтобы очистить поле,
    просто не включайте его в JSON. Пустой объект {} ничего не меняет и
    возвращает текущий рецепт.
    """

    name = serializers.CharField(required=False, allow_blank=True)
    image_key = serializers.CharField(required=False, allow_blank=True)
    tags = serializers.ListField(
        required=False, child=serializers.CharField(allow_blank=True)
    )
    cooking_time = serializers.IntegerField(required=False)
    ingredients = serializers.ListField(
        required=False, child=RecipeIngredientInputSerializer()
    )
    blocks = serializers.ListField(
        required=False, child=RecipeBlockInputSerializer()
    )

    def to_struct(self) -> RecipeUpdateIn:
        """validated_data -> контрактная структура RecipeUpdateIn."""
        data = self.validated_data
        return RecipeUpdateIn(
            name=data.get("name", msgspec.UNSET),
            image_key=data.get("image_key", msgspec.UNSET),
            tags=data.get("tags", msgspec.UNSET),
            cooking_time=data.get("cooking_time", msgspec.UNSET),
            ingredients=[
                RecipeIngredientInput(**item) for item in data["ingredients"]
            ]
            if "ingredients" in data
            else msgspec.UNSET,
            blocks=[RecipeBlockInput(**item) for item in data["blocks"]]
            if "blocks" in data
            else msgspec.UNSET,
        )


@final
class RecipeListOutSerializer(OutStructSerializer):
    """Рецепт в списке (listRecipes).

    То же, что RecipeOut, но без blocks: блоки контента отдаются только в
    детальном просмотре (GET /api/v1/recipes/{recipe_id}/). text -
    денормализованное превью.
    """

    id = serializers.IntegerField()
    name = serializers.CharField()
    image = serializers.CharField()
    text = serializers.CharField()
    cooking_time = serializers.IntegerField()
    tags = TagOutSerializer(many=True)
    author = UserPublicOutSerializer()
    ingredients = RecipeIngredientOutSerializer(many=True)
    is_favorited = serializers.BooleanField()
    is_in_shopping_cart = serializers.BooleanField()


@final
class RecipeOutSerializer(OutStructSerializer):
    """Полное представление рецепта.

    Возвращается в детальном просмотре и в ответах создания, обновления,
    добавления в избранное и корзину; содержит blocks (блоки контента). В
    списке рецептов отдаётся RecipeListOut, без блоков. text -
    денормализованное превью: бэкенд склеивает тексты text-блоков пустой
    строкой.
    """

    id = serializers.IntegerField()
    name = serializers.CharField()
    image = serializers.CharField()
    text = serializers.CharField()
    cooking_time = serializers.IntegerField()
    tags = TagOutSerializer(many=True)
    author = UserPublicOutSerializer()
    ingredients = RecipeIngredientOutSerializer(many=True)
    blocks = RecipeBlockOutSerializer(many=True)
    is_favorited = serializers.BooleanField()
    is_in_shopping_cart = serializers.BooleanField()
