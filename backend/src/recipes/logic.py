"""Доменная логика «каталог и рецепты» (приложение recipes).

Два сервиса одного домена в одном модуле:

- RecipesService — CRUD рецептов, лента, каноническая ссылка;
- CatalogService — справочники тегов/ингредиентов (кэшируются) и
  presign-загрузки.

Слой services/ расформирован: доменная логика живёт внутри своего
приложения (``logic.py``). Кэш-ключи и инвалидация каталога — в
``recipes.cache`` (сигналы не должны зависеть от логики, логика — от
сигналов; константы при этом общие). Избранное/корзина/выгрузка PDF —
в приложении cart (cart.logic), здесь только чтение его моделей для
per-user флагов RecipeOut (штатный кросс-аппный импорт моделей;
импорт СЕРВИСОВ чужого приложения запрещён).
"""

import re
import uuid
from typing import TYPE_CHECKING, Final, Literal, cast

import msgspec
import structlog
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import IntegrityError, models, transaction
from django.db.models import Exists, OuterRef, QuerySet
from dmr.pagination import Page, Paginated
from msgspec.json import decode as msgspec_decode
from msgspec.json import encode as msgspec_encode

from api.errors import (
    AlreadyExists,
    DomainError,
    ImageKeyForbidden,
    ImageKeyNotFound,
    NotFound,
)
from api.generated.actor import AnonActor, AuthActor
from api.generated.contracts import (
    CreateIngredientCommand,
    CreatePresignedUploadCommand,
    CreateRecipeCommand,
    CreateTagCommand,
    DeleteRecipeCommand,
    GetRecipeCommand,
    GetRecipeLinkCommand,
    ListRecipesCommand,
    MissingType,
    SearchIngredientsCommand,
    UpdateRecipeCommand,
)
from api.generated.schemas import (
    IngredientOut,
    LinkOut,
    PresignUploadOut,
    RecipeBlockInput,
    RecipeBlockOut,
    RecipeGalleryItemOut,
    RecipeIngredientAlternativeOut,
    RecipeIngredientInput,
    RecipeIngredientOut,
    RecipeListOut,
    RecipeOut,
    TagOut,
    UserPublicOut,
)
from cart.models import Favorite, ShoppingCart
from foodgram import settings
from foodgram.infra.storage import ObjectStoragePort
from foodgram.models import Subscription, User
from recipes import dto
from recipes.cache import (
    INGREDIENTS_CACHE_KEY,
    INGREDIENTS_TTL_SECONDS,
    INGREDIENTS_VERSION_KEY,
    TAGS_CACHE_KEY,
    TAGS_TTL_SECONDS,
)
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeGalleryItem,
    RecipeIngredient,
    Tag,
)

logger = structlog.get_logger(__name__)

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager

_MAX_RECIPE_NAME_LENGTH: Final[int] = 100
_UUID_RE: Final[re.Pattern[str]] = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
)
_IMAGE_KEY_RE: Final[re.Pattern[str]] = re.compile(
    r"^recipes/(?P<user_id>\d+)/"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    r"\.(?:png|jpe?g|webp|gif)$",
)
_ATTACHMENT_KEY_RE: Final[re.Pattern[str]] = re.compile(
    r"^recipes/(?P<user_id>\d+)/attachments/"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    r"\.(?:png|jpe?g|webp|avif|mp4|webm)$",
)

#: Лимиты presign (per-purpose); для recipe_attachment лимит зависит от
#: content_type (см. _ATTACHMENT_CONTENT_TYPE_LIMITS).
PURPOSE_LIMITS: dict[str, int] = {
    "recipe_image": 10 * 1024 * 1024,
    "avatar": 2 * 1024 * 1024,
}
PURPOSE_PREFIXES: dict[str, str] = {
    "recipe_image": "recipes",
    "avatar": "avatars",
    "recipe_attachment": "recipes",
}
_ATTACHMENT_CONTENT_TYPE_LIMITS: Final[dict[str, int]] = {
    "image/jpeg": 10 * 1024 * 1024,
    "image/png": 10 * 1024 * 1024,
    "image/webp": 10 * 1024 * 1024,
    "image/avif": 10 * 1024 * 1024,
    "video/mp4": 100 * 1024 * 1024,
    "video/webm": 100 * 1024 * 1024,
}
#: «Картиночные» purpose: recipe_image и avatar (AVIF конвертирует клиент).
_IMAGE_CONTENT_TYPES: Final[frozenset[str]] = frozenset(
    {"image/png", "image/jpeg", "image/webp", "image/gif", "image/avif"},
)
#: Допустимые content_type вложений рецепта (изображения + видео).
_ATTACHMENT_CONTENT_TYPES: Final[frozenset[str]] = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/avif",
        "video/mp4",
        "video/webm",
    },
)
CONTENT_TYPE_EXT: dict[str, str] = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/avif": "avif",
    "video/mp4": "mp4",
    "video/webm": "webm",
}

#: Транслит кириллицы для генерации slug тегов (простая таблица,
#: стилистика — как в широко используемых транслит-схемах).
_CYRILLIC_TRANSLIT: Final[dict[str, str]] = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "е": "e",
    "ё": "e",
    "ж": "zh",
    "з": "z",
    "и": "i",
    "й": "i",
    "к": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "kh",
    "ц": "ts",
    "ч": "ch",
    "ш": "sh",
    "щ": "shch",
    "ъ": "",
    "ы": "y",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
}
_TAG_SLUG_MAX_LENGTH: Final[int] = 64
_TAG_SLUG_SUFFIX_LENGTH: Final[int] = 8
#: Минимум строк в группе взаимозаменяемых альтернатив.
_MIN_GROUP_ROWS: Final[int] = 2


class _PreparedBlock:
    """Несохранённый блок контента (+ строки галереи для kind=gallery).

    Валидация payload'а строит эти пары; сохраняет их _save_blocks
    (сначала блок — чтобы получить pk, затем строки галереи).
    """

    __slots__ = ("block", "gallery_items")

    def __init__(
        self,
        block: RecipeBlock,
        gallery_items: list[RecipeGalleryItem],
    ) -> None:
        self.block = block
        self.gallery_items = gallery_items


class RecipesService:
    """Рецепты: CRUD, лента с фильтрами, каноническая ссылка."""

    def __init__(self, storage: ObjectStoragePort) -> None:
        self._storage = storage

    # --- recipes --------------------------------------------------------

    def list_recipes(  # noqa: WPS211, PLR0912
        self, *, actor: AnonActor, command: ListRecipesCommand
    ) -> Paginated[RecipeListOut]:
        """Список с фильтрами; AND по slug; per-user флаги через Exists."""
        viewer_id = actor.viewer_id
        queryset = Recipe.objects.select_related("author").prefetch_related(
            "tags",
            "recipe_ingredients__ingredient",
        )
        if not isinstance(command.author, MissingType):
            queryset = queryset.filter(author_id=command.author)
        # Классическая семантика Foodgram: рецепт попадает в выдачу,
        # если у него есть ХОТЯ БЫ ОДИН из выбранных тегов (OR), а не все.
        if command.tags:
            queryset = queryset.filter(
                tags__slug__in=command.tags,
            ).distinct()
        if viewer_id is not None:
            queryset = queryset.annotate(
                fav=Exists(
                    Favorite.objects.filter(
                        user_id=viewer_id,
                        recipe=OuterRef("pk"),
                    ),
                ),
                cart=Exists(
                    ShoppingCart.objects.filter(
                        user_id=viewer_id,
                        recipe=OuterRef("pk"),
                    ),
                ),
                subs=Exists(
                    Subscription.objects.filter(
                        user_id=viewer_id,
                        author=OuterRef("author_id"),
                    ),
                ),
            )
        else:
            if command.is_favorited:
                return self._empty_page(command.limit)
            if command.is_in_shopping_cart:
                return self._empty_page(command.limit)
        if command.is_favorited:
            queryset = queryset.filter(**{"fav": True})
        if command.is_in_shopping_cart:
            queryset = queryset.filter(**{"cart": True})
        queryset = queryset.order_by("-created_at", "-id")
        paginator = Paginator(queryset, command.limit)
        page_obj = paginator.get_page(command.page)
        items = [
            self._recipe_list_out(item, viewer_id)
            for item in page_obj.object_list
        ]
        return Paginated(
            count=paginator.count,
            num_pages=paginator.num_pages,
            per_page=paginator.per_page,
            page=Page(number=page_obj.number, object_list=items),
        )

    def get_recipe(
        self, *, actor: AnonActor, command: GetRecipeCommand
    ) -> RecipeOut:
        """Карточка рецепта; 404 если нет."""
        return self._get_recipe_out(
            command.recipe_id,
            viewer_id=actor.viewer_id,
        )

    def create_recipe(
        self, *, actor: AuthActor, command: CreateRecipeCommand
    ) -> RecipeOut:
        """Создание: теги по slug, ингредиенты по id, image_key из storage.

        Контент — блоки blocks (минимум 1; порядок массива = order);
        Recipe.text — денормализованное превью из text-блоков.
        """
        user = self._require_user(actor.user_id)
        self._check_image_key(user, command.image_key)
        if self._storage.head_object(key=command.image_key) is None:
            raise ImageKeyNotFound("image_key")
        tags = self._resolve_tags(command.tags)
        ingredients = self._resolve_ingredients(command.ingredients)
        blocks = self._resolve_blocks(user, command.blocks)
        with transaction.atomic():
            recipe = Recipe.objects.create(
                author=user,
                name=command.name,
                image_key=command.image_key,
                text=_preview_text(blocks),
                cooking_time=command.cooking_time,
            )
            recipe.tags.set(tags)
            RecipeIngredient.objects.bulk_create(
                [
                    RecipeIngredient(
                        recipe=recipe,
                        ingredient=ingredient,
                        amount=amount,
                        group=group,
                    )
                    for ingredient, amount, group in ingredients
                ]
            )
            self._save_blocks(recipe, blocks)
            return self._recipe_out_created(
                recipe,
                author=user,
                tags=tags,
                ingredients=ingredients,
            )

    def update_recipe(  # noqa: PLR0912, C901
        self, *, actor: AuthActor, command: UpdateRecipeCommand
    ) -> RecipeOut:
        """PATCH: валидация полей до транзакции + очистка старого image_key."""
        user = self._require_user(actor.user_id)
        recipe = (
            Recipe.objects.filter(id=command.recipe_id)
            .select_related("author")
            .first()
        )
        if recipe is None:
            raise NotFound("recipe not found")
        if _recipe_author_id(recipe) != user.pk:
            raise DomainError(
                "only the author can update the recipe",
                status=403,
            )

        updates = self._validate_and_collect_updates(user, recipe, command)

        resolved_tags: list[Tag] | None = None
        if not isinstance(command.tags, MissingType):
            if not command.tags:
                raise DomainError(
                    "tags cannot be empty",
                    loc=["tags"],
                    status=400,
                )
            resolved_tags = self._resolve_tags(command.tags)

        resolved_ingredients: (
            list[tuple[Ingredient, int, uuid.UUID | None]] | None
        ) = None
        if not isinstance(command.ingredients, MissingType):
            if not command.ingredients:
                raise DomainError(
                    "ingredients cannot be empty",
                    loc=["ingredients"],
                    status=400,
                )
            resolved_ingredients = self._resolve_ingredients(
                command.ingredients
            )

        resolved_blocks: list[_PreparedBlock] | None = None
        if not isinstance(command.blocks, MissingType):
            if not command.blocks:
                raise DomainError(
                    "blocks cannot be empty",
                    loc=["blocks"],
                    status=400,
                )
            resolved_blocks = self._resolve_blocks(user, command.blocks)
            updates["text"] = _preview_text(resolved_blocks)

        old_image_key = recipe.image_key if "image_key" in updates else None

        with transaction.atomic():
            if updates:
                for field, value in updates.items():
                    setattr(recipe, field, value)
                recipe.save(update_fields=list(updates))
            if resolved_tags is not None:
                recipe.tags.set(resolved_tags)
            if resolved_ingredients is not None:
                _recipe_ingredient_links(recipe).all().delete()
                RecipeIngredient.objects.bulk_create(
                    [
                        RecipeIngredient(
                            recipe=recipe,
                            ingredient=ingredient,
                            amount=amount,
                            group=group,
                        )
                        for ingredient, amount, group in resolved_ingredients
                    ]
                )
            if resolved_blocks is not None:
                _recipe_blocks(recipe).all().delete()
                self._save_blocks(recipe, resolved_blocks)
            out = self._get_recipe_out(recipe.pk, viewer_id=user.pk)

        if old_image_key is not None:
            transaction.on_commit(lambda: self._safe_delete(old_image_key))
        return out

    def delete_recipe(
        self, *, actor: AuthActor, command: DeleteRecipeCommand
    ) -> None:
        """Удаляет рецепт; объект из storage — после коммита."""
        user = self._require_user(actor.user_id)
        recipe = Recipe.objects.filter(id=command.recipe_id).first()
        if recipe is None:
            raise NotFound("recipe not found")
        if _recipe_author_id(recipe) != user.pk:
            raise DomainError(
                "only the author can delete the recipe",
                status=403,
            )
        image_key = recipe.image_key
        with transaction.atomic():
            locked = Recipe.objects.select_for_update().get(
                id=command.recipe_id
            )
            locked.delete()
        transaction.on_commit(lambda: self._safe_delete(image_key))

    def get_recipe_link(self, *, command: GetRecipeLinkCommand) -> LinkOut:
        """Каноническая ссылка {BASE_URL}/recipes/{id}/."""
        if not Recipe.objects.filter(id=command.recipe_id).exists():
            raise NotFound("recipe not found")
        return LinkOut(
            link=f"{settings.BASE_URL}/recipes/{command.recipe_id}/"
        )

    # --- internals -----------------------------------------------------------

    def _validate_and_collect_updates(
        self,
        user: User,
        recipe: Recipe,
        command: UpdateRecipeCommand,
    ) -> dict[str, object]:
        """Валидирует переданные скалярные поля PATCH и собирает updates."""
        updates: dict[str, object] = {}
        if not isinstance(command.name, MissingType):
            if not command.name or len(command.name) > _MAX_RECIPE_NAME_LENGTH:
                raise DomainError(
                    "invalid recipe name",
                    loc=["name"],
                    status=400,
                )
            updates["name"] = command.name

        if not isinstance(command.cooking_time, MissingType):
            if command.cooking_time < 1:
                raise DomainError(
                    "cooking_time must be >= 1",
                    loc=["cooking_time"],
                    status=400,
                )
            updates["cooking_time"] = command.cooking_time

        new_image_key = command.image_key
        if (
            not isinstance(new_image_key, MissingType)
            and new_image_key != recipe.image_key
        ):
            self._check_image_key(user, new_image_key)
            if self._storage.head_object(key=new_image_key) is None:
                raise ImageKeyNotFound("image_key")
            updates["image_key"] = new_image_key

        return updates

    def _require_user(self, user_id: int) -> User:
        """Загружает активного пользователя; 401 если нет."""
        user = User.objects.filter(id=user_id).first()
        if user is None or not user.is_active:
            raise DomainError("user is not active", status=401)
        return user

    def _get_recipe_out(
        self, recipe_id: int, *, viewer_id: int | None
    ) -> RecipeOut:
        """Единая сборка RecipeOut — recipes/dto.py (общая с cart)."""
        return dto.get_recipe_out(
            recipe_id,
            viewer_id=viewer_id,
            storage=self._storage,
        )

    def _recipe_out_created(
        self,
        recipe: Recipe,
        *,
        author: User,
        tags: list[Tag],
        ingredients: list[tuple[Ingredient, int, uuid.UUID | None]],
    ) -> RecipeOut:
        """RecipeOut сразу после создания — без лишних запросов.

        Строки состава сгруппированы по group (bulk_create сохранял
        порядок списка): первая строка группы — основная, остальные —
        alternatives. Блоки (уже сохранённые) читаются из БД — там
        расставлены pk и порядок.
        """
        rows_by_group: dict[uuid.UUID, list[tuple[Ingredient, int]]] = {}
        for ingredient, amount, group in ingredients:
            if group is not None:
                rows_by_group.setdefault(group, []).append(
                    (ingredient, amount)
                )
        return RecipeOut(
            id=recipe.pk,
            name=recipe.name,
            image=self._image_url(recipe.image_key),
            text=recipe.text,
            cooking_time=recipe.cooking_time,
            tags=[
                TagOut(id=tag.pk, name=tag.name, slug=tag.slug) for tag in tags
            ],
            author=self._user_public(author, is_subscribed=False),
            ingredients=[
                self._recipe_ingredient_created(
                    ingredient,
                    amount,
                    group,
                    rows_by_group,
                )
                for ingredient, amount, group in ingredients
                # группу отдаём одной строкой — только первичную по pk
                if group is None
                or rows_by_group[group][0][0].pk == ingredient.pk
            ],
            blocks=self._block_outs_from_db(recipe),
            is_favorited=False,
            is_in_shopping_cart=False,
        )

    def _recipe_ingredient_created(
        self,
        ingredient: Ingredient,
        amount: int,
        group: uuid.UUID | None,
        rows_by_group: dict[uuid.UUID, list[tuple[Ingredient, int]]],
    ) -> RecipeIngredientOut:
        """Строка состава созданного рецепта с alternatives своей группы."""
        alternatives = [
            RecipeIngredientAlternativeOut(
                id=row_ingredient.pk,
                name=row_ingredient.name,
                measurement_unit=row_ingredient.measurement_unit,
                amount=row_amount,
            )
            for row_ingredient, row_amount in (
                rows_by_group.get(group, []) if group is not None else []
            )
            if row_ingredient.pk != ingredient.pk
        ]
        return RecipeIngredientOut(
            id=ingredient.pk,
            name=ingredient.name,
            measurement_unit=ingredient.measurement_unit,
            amount=amount,
            alternatives=alternatives,
        )

    def _block_outs_from_db(self, recipe: Recipe) -> list[RecipeBlockOut]:
        """Сборка RecipeBlockOut созданного рецепта — чтение из БД.

        PK блоков и строк галереи расставляет bulk_create/запрос; порядок
        — Meta.ordering (order, id) и (order, id) у строк галереи.
        """
        items_by_block: dict[int, list[RecipeGalleryItem]] = {}
        gallery_items = RecipeGalleryItem.objects.filter(
            block__recipe_id=recipe.pk,
        ).order_by("order", "id")
        for gallery_item in gallery_items:
            items_by_block.setdefault(gallery_item.block_id, []).append(
                gallery_item
            )
        return [
            self._block_out(block, items_by_block.get(block.pk or 0, []))
            for block in recipe.blocks.all()
        ]

    def _block_out(
        self,
        block: RecipeBlock,
        gallery_items: list[RecipeGalleryItem],
    ) -> RecipeBlockOut:
        """RecipeBlockOut блока: payload по kind, прочие поля — UNSET."""
        kind = cast(
            'Literal["text", "image", "video", "video_link", "gallery"]',
            block.kind,
        )
        if kind == RecipeBlock.KIND_TEXT:
            return RecipeBlockOut(
                id=block.pk,
                kind=kind,
                order=block.order,
                text=block.text,
            )
        if kind == RecipeBlock.KIND_GALLERY:
            return RecipeBlockOut(
                id=block.pk,
                kind=kind,
                order=block.order,
                items=[
                    RecipeGalleryItemOut(
                        id=gallery_item.pk,
                        url=self._image_url(str(gallery_item.object_key)),
                        order=gallery_item.order,
                    )
                    for gallery_item in gallery_items
                ],
            )
        if kind == RecipeBlock.KIND_VIDEO_LINK:
            payload_url = block.url or ""
        else:
            payload_url = self._image_url(block.object_key or "")
        return RecipeBlockOut(
            id=block.pk,
            kind=kind,
            order=block.order,
            url=payload_url,
        )

    def _resolve_blocks(
        self,
        user: User,
        block_inputs: list[RecipeBlockInput],
    ) -> list[_PreparedBlock]:
        """Валидация блоков → несохранённые строки (order = индекс).

        kind=image|video: обязателен upload_key с префиксом
        recipes/{user_id}/attachments/ (чужой → 403), объект должен быть в
        storage (нет → 400). kind=video_link: обязателен https-url.
        kind=gallery: непустой items из таких же upload_key.
        kind=text: непустой markdown-текст.
        """
        blocks: list[_PreparedBlock] = []
        for index, block_input in enumerate(block_inputs):
            kind = block_input.kind
            if kind == RecipeBlock.KIND_TEXT:
                text = _unset_to_none(block_input.text) or ""
                if not text:
                    raise DomainError(
                        "text block requires text",
                        loc=["blocks"],
                        status=400,
                    )
                blocks.append(
                    _PreparedBlock(
                        RecipeBlock(kind=kind, text=text, order=index),
                        [],
                    ),
                )
                continue
            if kind == RecipeBlock.KIND_VIDEO_LINK:
                url = _unset_to_none(block_input.url)
                if url is None or not url.startswith("https://"):
                    raise DomainError(
                        "video_link block requires an https url",
                        loc=["blocks"],
                        status=400,
                    )
                blocks.append(
                    _PreparedBlock(
                        RecipeBlock(kind=kind, url=url, order=index),
                        [],
                    ),
                )
                continue
            if kind == RecipeBlock.KIND_GALLERY:
                upload_keys = _unset_to_none_list(block_input.items)
                if not upload_keys:
                    raise DomainError(
                        "gallery block requires items",
                        loc=["blocks"],
                        status=400,
                    )
                for upload_key in upload_keys:
                    self._check_block_key(user, upload_key)
                    if self._storage.head_object(key=upload_key) is None:
                        raise ImageKeyNotFound("blocks")
                gallery_items = [
                    RecipeGalleryItem(object_key=upload_key, order=order)
                    for order, upload_key in enumerate(upload_keys)
                ]
                blocks.append(
                    _PreparedBlock(
                        RecipeBlock(kind=kind, order=index),
                        gallery_items,
                    ),
                )
                continue
            # kind=image|video — загруженный файл
            block_key = _unset_to_none(block_input.upload_key)
            if block_key is None:
                raise DomainError(
                    f"{kind} block requires upload_key",
                    loc=["blocks"],
                    status=400,
                )
            self._check_block_key(user, block_key)
            if self._storage.head_object(key=block_key) is None:
                raise ImageKeyNotFound("blocks")
            blocks.append(
                _PreparedBlock(
                    RecipeBlock(kind=kind, object_key=block_key, order=index),
                    [],
                ),
            )
        return blocks

    def _save_blocks(
        self,
        recipe: Recipe,
        blocks: list[_PreparedBlock],
    ) -> None:
        """Привязывает блоки к рецепту и сохраняет (bulk_create).

        Сохраняет САМИ переданные инстансы (recipe + bulk_create ставит pk
        на них); строки галереи привязываются к сохранённому блоку.
        """
        for prepared in blocks:
            prepared.block.recipe = recipe
        RecipeBlock.objects.bulk_create(
            [prepared.block for prepared in blocks]
        )
        gallery_rows = [
            RecipeGalleryItem(
                block=prepared.block,
                object_key=gallery_item.object_key,
                order=gallery_item.order,
            )
            for prepared in blocks
            for gallery_item in prepared.gallery_items
        ]
        if gallery_rows:
            RecipeGalleryItem.objects.bulk_create(gallery_rows)

    def _check_block_key(self, user: User, key: str) -> None:
        """Чужой префикс → 403; невалидный формат ключа загрузки → 400."""
        if not key.startswith(f"recipes/{user.pk}/attachments/"):
            raise ImageKeyForbidden()
        if _ATTACHMENT_KEY_RE.fullmatch(key) is None:
            raise DomainError(
                "invalid block upload_key format",
                loc=["blocks"],
                status=400,
            )

    def _empty_page(self, limit: int) -> Paginated[RecipeListOut]:
        """Пустой page для is_favorited/is_in_shopping_cart без viewer."""
        return Paginated(
            count=0,
            num_pages=1,
            per_page=limit,
            page=Page(number=1, object_list=[]),
        )

    def _resolve_tags(self, slugs: list[str]) -> list[Tag]:
        """Резолв slug → Tag; несуществующий → 400 loc=["tags"]."""
        tags = list(Tag.objects.filter(slug__in=slugs))
        if len(tags) != len(set(slugs)):
            raise DomainError(
                "unknown tag slug",
                loc=["tags"],
                status=400,
            )
        return tags

    def _resolve_ingredients(
        self,
        items: list[RecipeIngredientInput],
    ) -> list[tuple[Ingredient, int, uuid.UUID | None]]:
        """Резолв id → (ingredient, amount, group); дубликаты/несущ. → 400.

        group — валидная uuid-строка или отсутствует; в одной группе должно
        быть ≥ 2 строки (иначе 400, loc=["ingredients"]).
        """
        seen: set[int] = set()
        groups: dict[uuid.UUID, int] = {}
        parsed_groups: list[uuid.UUID | None] = []
        for item in items:
            if item.id in seen:
                raise DomainError(
                    "duplicate ingredient id",
                    loc=["ingredients"],
                    status=400,
                )
            seen.add(item.id)
            group = _parse_group_uuid(item)
            parsed_groups.append(group)
            if group is not None:
                groups[group] = groups.get(group, 0) + 1
        undersized = sorted(
            str(key)
            for key, count in groups.items()
            if count < _MIN_GROUP_ROWS
        )
        if undersized:
            raise DomainError(
                "ingredient group needs at least 2 ingredients",
                loc=["ingredients"],
                status=400,
            )
        found: dict[int, Ingredient] = {
            ingredient.pk: ingredient
            for ingredient in Ingredient.objects.filter(id__in=seen)
        }
        if len(found) != len(seen):
            raise DomainError(
                "unknown ingredient id",
                loc=["ingredients"],
                status=400,
            )
        return [
            (found[item.id], item.amount, group)
            for item, group in zip(items, parsed_groups, strict=True)
        ]

    def _check_image_key(self, user: User, key: str) -> None:
        """Чужой префикс → 403; невалидный формат ключа → 400."""
        if not key.startswith(f"recipes/{user.pk}/"):
            raise ImageKeyForbidden()
        if _IMAGE_KEY_RE.fullmatch(key) is None:
            raise DomainError(
                "invalid image_key format",
                loc=["image_key"],
                status=400,
            )

    def _safe_delete(self, key: str) -> None:
        """Удаляет объект; ошибки логируются."""
        try:
            self._storage.delete_object(key=key)
        except Exception:  # noqa: BLE001
            logger.exception("Не удалось удалить объект %s", key)

    def _image_url(self, key: str) -> str:
        return self._storage.build_public_url(key=key)

    def _user_public(
        self,
        user: User,
        *,
        is_subscribed: bool,
    ) -> UserPublicOut:
        """Единая сборка карточки автора — recipes/dto.py."""
        return dto.user_public(
            user,
            is_subscribed=is_subscribed,
            storage=self._storage,
        )

    def _recipe_list_out(
        self,
        recipe: Recipe,
        viewer_id: int | None,
    ) -> RecipeListOut:
        """Сборка RecipeListOut для списка (без attachments) — dto.py."""
        return dto.recipe_list_out(
            recipe,
            viewer_id=viewer_id,
            storage=self._storage,
        )


def _recipe_author_id(recipe: Recipe) -> int:
    """author_id — attname FK, добавляется метаклассом Django.

    django-stubs объявляет только ``pk: Any``, а плагина для pyright нет,
    поэтому прямой доступ к аттрибуту подавлен точечным pyright-ignore
    (единственное такое место для author_id).
    """
    return recipe.author_id  # pyright: ignore


def _require_active_user(user_id: int) -> User:
    """Загружает активного пользователя; 401 если нет (общий хелпер)."""
    user = User.objects.filter(id=user_id).first()
    if user is None or not user.is_active:
        raise DomainError("user is not active", status=401)
    return user


def _find_name_insensitive[ModelT: models.Model](
    queryset: QuerySet[ModelT],
    name: str,
) -> ModelT | None:
    """Строка с именем, совпадающим case-insensitive (casefold).

    Python-side сравнение, а не ``iexact``: SQLite (тесты/локально)
    сворачивает регистр только ASCII, кириллица требует casefold;
    на PostgreSQL поведение то же самое.
    """
    folded = name.casefold()
    matched_name = next(
        (
            str(existing)
            for existing in queryset.values_list("name", flat=True)
            if str(existing).casefold() == folded
        ),
        None,
    )
    if matched_name is None:
        return None
    return queryset.filter(name=matched_name).first()


def _recipe_ingredient_links(
    recipe: Recipe,
) -> RelatedManager[RecipeIngredient]:
    """recipe_ingredients — reverse-FK менеджер от метакласса Django.

    Аналогично author_id: атрибута нет ни в django-stubs, ни в исходнике
    модели (related_name резолвит только плагин mypy), поэтому точечный
    pyright-ignore; аннотация возврата сохраняет типизацию .all().
    """
    return recipe.recipe_ingredients  # pyright: ignore


def _recipe_blocks(recipe: Recipe) -> RelatedManager[RecipeBlock]:
    """Blocks — reverse-FK менеджер от метакласса Django (см. выше)."""
    return recipe.blocks  # pyright: ignore


def _preview_text(blocks: list[_PreparedBlock]) -> str:
    """Превью: тексты text-блоков через пустую строку.

    Участвует в поиске/карточках как раньше; пустые тексты (их не бывает:
    text-блок требует непустой текст) не пропускают лишние разделители.
    """
    return "\n\n".join(
        prepared.block.text
        for prepared in blocks
        if prepared.block.kind == RecipeBlock.KIND_TEXT
    )


def _unset_to_none(value: str | msgspec.UnsetType) -> str | None:
    """Unset-поле блока (не передано) → None."""
    if isinstance(value, msgspec.UnsetType):
        return None
    return value


def _unset_to_none_list(
    value: list[str] | msgspec.UnsetType,
) -> list[str]:
    """Unset-список items gallery-блока (не передан) → пустой список."""
    if isinstance(value, msgspec.UnsetType):
        return []
    return value


def _parse_group_uuid(item: RecipeIngredientInput) -> uuid.UUID | None:
    """Group строки состава: отсутствует → None; не uuid-строка → 400."""
    raw_group = item.group
    if isinstance(raw_group, msgspec.UnsetType):
        return None
    if _UUID_RE.fullmatch(raw_group) is None:
        raise DomainError(
            "invalid ingredient group uuid",
            loc=["ingredients"],
            status=400,
        )
    return uuid.UUID(raw_group)


def _transliterate(name: str) -> str:
    """Кириллица → латиница (строчные); прочие символы без изменений."""
    return "".join(_CYRILLIC_TRANSLIT.get(char, char) for char in name.lower())


def _generate_tag_slug(name: str) -> str:
    """Slug тега: транслит имени; пустой/занятый → суффикс uuid4.hex[:8]."""
    raw = _transliterate(name)
    slug = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    if slug and not Tag.objects.filter(slug=slug).exists():
        return slug[:_TAG_SLUG_MAX_LENGTH]
    suffix = uuid.uuid4().hex[:_TAG_SLUG_SUFFIX_LENGTH]
    base = slug[: _TAG_SLUG_MAX_LENGTH - _TAG_SLUG_SUFFIX_LENGTH - 1]
    return f"{base}-{suffix}" if base else suffix


class CatalogService:
    """Теги/ингредиенты (кэшируются) и presign-загрузки."""

    def __init__(self, storage: ObjectStoragePort) -> None:
        self._storage = storage

    def create_tag(
        self,
        *,
        actor: AuthActor,
        command: CreateTagCommand,
    ) -> TagOut:
        """Get-or-create тега: дубликат name (casefold) → существующий.

        slug генерируется из транслита имени; пустой/занятый — с суффиксом
        uuid4.hex[:8]. Кэш списка тегов сбрасывает сигнал post_save.
        """
        _require_active_user(actor.user_id)
        existing = _find_name_insensitive(Tag.objects.all(), command.name)
        if existing is not None:
            return TagOut(
                id=existing.pk, name=existing.name, slug=existing.slug
            )
        try:
            tag = Tag.objects.create(
                name=command.name,
                slug=_generate_tag_slug(command.name),
            )
        except IntegrityError as err:
            # Гонка создания: имя мог занять параллельный запрос
            re_fetched = _find_name_insensitive(
                Tag.objects.all(), command.name
            )
            if re_fetched is None:
                raise AlreadyExists(
                    "tag already exists", loc=["name"]
                ) from err
            return TagOut(
                id=re_fetched.pk, name=re_fetched.name, slug=re_fetched.slug
            )
        return TagOut(id=tag.pk, name=tag.name, slug=tag.slug)

    def create_ingredient(
        self,
        *,
        actor: AuthActor,
        command: CreateIngredientCommand,
    ) -> IngredientOut:
        """Get-or-create ингредиента: дубликат name (casefold) → существующий.

        Новый ингредиент получает created_by = автор запроса (кастомные
        ингредиенты пользователей). Кэш поиска сбрасывает сигнал post_save.
        """
        _require_active_user(actor.user_id)
        existing = _find_name_insensitive(
            Ingredient.objects.all(), command.name
        )
        if existing is not None:
            return IngredientOut(
                id=existing.pk,
                name=existing.name,
                measurement_unit=existing.measurement_unit,
            )
        ingredient = Ingredient.objects.create(
            name=command.name,
            measurement_unit=command.measurement_unit,
            created_by_id=actor.user_id,
        )
        return IngredientOut(
            id=ingredient.pk,
            name=ingredient.name,
            measurement_unit=ingredient.measurement_unit,
        )

    def list_tags(self) -> list[TagOut]:
        """Теги из кэша Redis; источник — БД."""
        cached = cache.get(TAGS_CACHE_KEY)
        if cached is not None:
            try:
                return msgspec_decode(cached, type=list[TagOut])
            except msgspec.DecodeError:
                pass  # битый кэш — пересоздаём
        tags = [
            TagOut(id=tag.pk, name=tag.name, slug=tag.slug)
            for tag in Tag.objects.order_by("id")
        ]
        cache.set(
            TAGS_CACHE_KEY,
            msgspec_encode(tags),
            timeout=TAGS_TTL_SECONDS,
        )
        return tags

    def search_ingredients(
        self, *, command: SearchIngredientsCommand
    ) -> Paginated[IngredientOut]:
        """Поиск по подстроке; кэш per-(name, page, limit)."""
        name = None if isinstance(command.name, MissingType) else command.name
        normalized = (name or "").lower()
        key = INGREDIENTS_CACHE_KEY.format(
            query=f"{normalized}:{command.page}:{command.limit}",
            version=cache.get_or_set(
                INGREDIENTS_VERSION_KEY,
                default=1,
                timeout=None,
            ),
        )
        cached = cache.get(key)
        if cached is not None:
            decoded: Paginated[IngredientOut] = msgspec_decode(
                cached,
                type=Paginated[IngredientOut],
            )
            return decoded
        queryset = Ingredient.objects.order_by("name", "id")
        if normalized:
            queryset = queryset.filter(name__icontains=normalized)
        paginator = Paginator(queryset, command.limit)
        page_obj = paginator.get_page(command.page)
        items = [
            IngredientOut(
                id=ingredient.pk,
                name=ingredient.name,
                measurement_unit=ingredient.measurement_unit,
            )
            for ingredient in page_obj.object_list
        ]
        result = Paginated(
            count=paginator.count,
            num_pages=paginator.num_pages,
            per_page=paginator.per_page,
            page=Page(number=page_obj.number, object_list=items),
        )
        cache.set(
            key,
            msgspec_encode(result),
            timeout=INGREDIENTS_TTL_SECONDS,
        )
        return result

    def create_presigned_upload(
        self, *, actor: AuthActor, command: CreatePresignedUploadCommand
    ) -> PresignUploadOut:
        """Presign: лимит per-purpose, ключ {prefix}/{uid}/{uuid}.{ext}.

        Лимит recipe_attachment зависит от content_type: изображения
        ≤ 10 MiB, видео ≤ 100 MiB. Подпись = точный content_type
        (SigV4), поэтому content_type должен входить в допустимый набор
        purpose'а. AVIF-конвертацию делает клиент — image/avif
        принимается как есть.
        """
        if command.purpose == "recipe_attachment":
            allowed = _ATTACHMENT_CONTENT_TYPES
            if command.content_type not in allowed:
                raise DomainError(
                    "content_type is not allowed for recipe_attachment",
                    loc=["content_type"],
                    status=400,
                )
            limit = _ATTACHMENT_CONTENT_TYPE_LIMITS[command.content_type]
        else:
            if command.content_type not in _IMAGE_CONTENT_TYPES:
                raise DomainError(
                    f"content_type is not allowed for {command.purpose}",
                    loc=["content_type"],
                    status=400,
                )
            limit = PURPOSE_LIMITS[command.purpose]
        if command.size_bytes > limit:
            raise DomainError(
                "size_bytes exceeds the per-purpose limit",
                loc=["size_bytes"],
                status=400,
            )
        ext = CONTENT_TYPE_EXT[command.content_type]
        if command.purpose == "recipe_attachment":
            object_key = (
                f"recipes/{actor.user_id}/attachments/{uuid.uuid4()}.{ext}"
            )
        else:
            prefix = PURPOSE_PREFIXES[command.purpose]
            object_key = f"{prefix}/{actor.user_id}/{uuid.uuid4()}.{ext}"
        upload_url = self._storage.presign_put(
            key=object_key,
            content_type=command.content_type,
            expires_in=300,
        )
        return PresignUploadOut(
            upload_url=upload_url,
            object_key=object_key,
            public_url=self._storage.build_public_url(key=object_key),
            expires_in=300,
        )
