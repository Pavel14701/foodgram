"""Справочники каталога: теги и ингредиенты + их кэшируемые выдачи.

Get-or-create по имени без учёта регистра (casefold - чтобы работала
кириллица на SQLite, где iexact сворачивает только ASCII). Кэш-ключи и
инвалидация - recipes.repositories.cache: сигналы приложения сбрасывают
кэш на каждом post_save/post_delete, отсюда читаются/пишутся те же
ключи. Постраничная выдача поиска - api.pagination.build_page (единый
строитель envelope). Presign-загрузки - отдельная политика
(recipes.services.uploads), не здесь.
"""

from typing import TypeVar

import msgspec
from django.core.cache import cache
from django.db import IntegrityError, models
from django.db.models import QuerySet
from msgspec.json import decode as msgspec_decode
from msgspec.json import encode as msgspec_encode

from api import pagination
from api.errors import AlreadyExists
from api.generated.schemas import IngredientOut, TagOut
from api.pagination import Paginated
from recipes.models import Ingredient, Tag
from recipes.presentation import dto
from recipes.repositories.cache import (
    INGREDIENTS_CACHE_KEY,
    INGREDIENTS_TTL_SECONDS,
    INGREDIENTS_VERSION_KEY,
    TAGS_CACHE_KEY,
    TAGS_TTL_SECONDS,
)
from recipes.repositories.slugs import generate_tag_slug

ModelT = TypeVar("ModelT", bound=models.Model)


def create_tag(name: str) -> TagOut:
    """Get-or-create тега: дубликат name (casefold) -> существующий.

    slug генерируется из транслита имени (recipes.repositories.slugs);
    пустой/занятый
    - с суффиксом uuid4.hex[:8]. Кэш списка тегов сбрасывает сигнал
    post_save.
    """
    existing = _find_name_insensitive(Tag.objects.all(), name)
    if existing is not None:
        return dto.tag_out(existing)
    try:
        tag = Tag.objects.create(name=name, slug=generate_tag_slug(name))
    except IntegrityError as err:
        # Гонка создания: имя мог занять параллельный запрос
        re_fetched = _find_name_insensitive(Tag.objects.all(), name)
        if re_fetched is None:
            raise AlreadyExists("tag already exists", loc=("name",)) from err
        return dto.tag_out(re_fetched)
    return dto.tag_out(tag)


def create_ingredient(
    *,
    name: str,
    measurement_unit: str,
    created_by_id: int,
) -> IngredientOut:
    """Get-or-create ингредиента: дубликат name (casefold) -> существующий.

    Новый ингредиент получает created_by = автор запроса (кастомные
    ингредиенты пользователей). Кэш поиска сбрасывает сигнал post_save.
    """
    existing = _find_name_insensitive(Ingredient.objects.all(), name)
    if existing is not None:
        return dto.ingredient_out(existing)
    ingredient = Ingredient.objects.create(
        name=name,
        measurement_unit=measurement_unit,
        created_by_id=created_by_id,
    )
    return dto.ingredient_out(ingredient)


def list_tags() -> list[TagOut]:
    """Теги из кэша Redis; источник - БД."""
    cached = cache.get(TAGS_CACHE_KEY)
    if cached is not None:
        try:
            return msgspec_decode(cached, type=list[TagOut])
        except msgspec.DecodeError:
            pass  # битый кэш - пересоздаём
    tags = [dto.tag_out(tag) for tag in Tag.objects.order_by("id")]
    cache.set(
        TAGS_CACHE_KEY,
        msgspec_encode(tags),
        timeout=TAGS_TTL_SECONDS,
    )
    return tags


def search_ingredients(
    *,
    name: str | None,
    page: int,
    limit: int,
) -> Paginated[IngredientOut]:
    """Поиск по подстроке; кэш per-(name, page, limit)."""
    normalized = (name or "").lower()
    key = INGREDIENTS_CACHE_KEY.format(
        query=f"{normalized}:{page}:{limit}",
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
    result = pagination.build_page(
        queryset,
        limit=limit,
        page=page,
        map_item=dto.ingredient_out,
    )
    cache.set(
        key,
        msgspec_encode(result),
        timeout=INGREDIENTS_TTL_SECONDS,
    )
    return result


def _find_name_insensitive(
    queryset: QuerySet[ModelT],
    name: str,
) -> ModelT | None:
    """Строка с именем, совпадающим case-insensitive (casefold).

    Python-side сравнение, а не ``iexact``: SQLite (тесты/локально)
    сворачивает регистр только ASCII, кириллица требует casefold;
    на PostgreSQL поведение то же самое.
    """
    folded = name.casefold()
    matched_name = None
    for existing in queryset.values_list("name", flat=True):
        candidate = str(existing)
        if candidate.casefold() == folded:
            matched_name = candidate
            break
    if matched_name is None:
        return None
    return queryset.filter(name=matched_name).first()
