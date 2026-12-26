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
from typing import TYPE_CHECKING, Final

import msgspec
import structlog
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Exists, OuterRef
from dmr.pagination import Page, Paginated
from msgspec.json import decode as msgspec_decode
from msgspec.json import encode as msgspec_encode

from api.errors import (
    DomainError,
    ImageKeyForbidden,
    ImageKeyNotFound,
    NotFound,
)
from api.generated.actor import AnonActor, AuthActor
from api.generated.contracts import (
    CreatePresignedUploadCommand,
    CreateRecipeCommand,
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
    RecipeIngredientInput,
    RecipeIngredientOut,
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
from recipes.models import Ingredient, Recipe, RecipeIngredient, Tag

logger = structlog.get_logger(__name__)

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager

_MAX_RECIPE_NAME_LENGTH: Final[int] = 100
_IMAGE_KEY_RE: Final[re.Pattern[str]] = re.compile(
    r"^recipes/(?P<user_id>\d+)/"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    r"\.(?:png|jpe?g|webp|gif)$",
)

PURPOSE_LIMITS: dict[str, int] = {
    "recipe_image": 10 * 1024 * 1024,
    "avatar": 2 * 1024 * 1024,
}
PURPOSE_PREFIXES: dict[str, str] = {
    "recipe_image": "recipes",
    "avatar": "avatars",
}
CONTENT_TYPE_EXT: dict[str, str] = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
}


class RecipesService:
    """Рецепты: CRUD, лента с фильтрами, каноническая ссылка."""

    def __init__(self, storage: ObjectStoragePort) -> None:
        self._storage = storage

    # --- recipes --------------------------------------------------------

    def list_recipes(  # noqa: WPS211, PLR0912
        self, *, actor: AnonActor, command: ListRecipesCommand
    ) -> Paginated[RecipeOut]:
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
            self._recipe_out(item, viewer_id) for item in page_obj.object_list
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
        """Создание: теги по slug, ингредиенты по id, image_key из storage."""
        user = self._require_user(actor.user_id)
        self._check_image_key(user, command.image_key)
        if self._storage.head_object(key=command.image_key) is None:
            raise ImageKeyNotFound("image_key")
        tags = self._resolve_tags(command.tags)
        ingredients = self._resolve_ingredients(command.ingredients)
        with transaction.atomic():
            recipe = Recipe.objects.create(
                author=user,
                name=command.name,
                image_key=command.image_key,
                text=command.text,
                cooking_time=command.cooking_time,
            )
            recipe.tags.set(tags)
            RecipeIngredient.objects.bulk_create(
                [
                    RecipeIngredient(
                        recipe=recipe,
                        ingredient=ingredient,
                        amount=amount,
                    )
                    for ingredient, amount in ingredients
                ]
            )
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

        resolved_ingredients: list[tuple[Ingredient, int]] | None = None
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
                        )
                        for ingredient, amount in resolved_ingredients
                    ]
                )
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

        if not isinstance(command.text, MissingType):
            if not command.text:
                raise DomainError(
                    "recipe text cannot be empty",
                    loc=["text"],
                    status=400,
                )
            updates["text"] = command.text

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
        ingredients: list[tuple[Ingredient, int]],
    ) -> RecipeOut:
        """RecipeOut сразу после создания — без лишних запросов."""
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
                RecipeIngredientOut(
                    id=ingredient.pk,
                    name=ingredient.name,
                    measurement_unit=ingredient.measurement_unit,
                    amount=amount,
                )
                for ingredient, amount in ingredients
            ],
            is_favorited=False,
            is_in_shopping_cart=False,
        )

    def _empty_page(self, limit: int) -> Paginated[RecipeOut]:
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
    ) -> list[tuple[Ingredient, int]]:
        """Резолв id → (ingredient, amount); дубликаты/несущ. → 400."""
        seen: set[int] = set()
        for item in items:
            if item.id in seen:
                raise DomainError(
                    "duplicate ingredient id",
                    loc=["ingredients"],
                    status=400,
                )
            seen.add(item.id)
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
        return [(found[item.id], item.amount) for item in items]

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

    def _recipe_out(
        self,
        recipe: Recipe,
        viewer_id: int | None,
    ) -> RecipeOut:
        """Единая сборка RecipeOut — recipes/dto.py."""
        return dto.recipe_out(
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


def _recipe_ingredient_links(
    recipe: Recipe,
) -> RelatedManager[RecipeIngredient]:
    """recipe_ingredients — reverse-FK менеджер от метакласса Django.

    Аналогично author_id: атрибута нет ни в django-stubs, ни в исходнике
    модели (related_name резолвит только плагин mypy), поэтому точечный
    pyright-ignore; аннотация возврата сохраняет типизацию .all().
    """
    return recipe.recipe_ingredients  # pyright: ignore


class CatalogService:
    """Теги/ингредиенты (кэшируются) и presign-загрузки."""

    def __init__(self, storage: ObjectStoragePort) -> None:
        self._storage = storage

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
        """Presign: лимит per-purpose, ключ {prefix}/{uid}/{uuid}.{ext}."""
        limit = PURPOSE_LIMITS[command.purpose]
        if command.size_bytes > limit:
            raise DomainError(
                "size_bytes exceeds the per-purpose limit",
                loc=["size_bytes"],
                status=400,
            )
        prefix = PURPOSE_PREFIXES[command.purpose]
        ext = CONTENT_TYPE_EXT[command.content_type]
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
