"""Кэш каталога (B1): list_tags идёт в БД один раз; инвалидация."""

import pytest
from django.core.cache import cache
from django.db import connection, reset_queries
from django.test.utils import CaptureQueriesContext

from api.generated.contracts import SearchIngredientsCommand
from foodgram.infra.storage import InMemoryStorage
from recipes.logic import CatalogService
from recipes.models import (
    Ingredient,
    Tag,
)
from recipes.repositories.cache import TAGS_CACHE_KEY

pytestmark = pytest.mark.db

STALE_CACHE_TIMEOUT = 3600
DEFAULT_PAGE = 1
DEFAULT_LIMIT = 6


def test_list_tags_cached(
    db: None,  # noqa: ARG001
    storage: InMemoryStorage,
) -> None:
    """Повторный list_tags берётся из кэша - число запросов не растёт."""
    service = CatalogService(storage=storage)
    assert len(service.list_tags()) == 0
    with CaptureQueriesContext(connection) as context:
        service.list_tags()
    assert len(context) == 0


def test_tag_invalidation_on_create(
    db: None,  # noqa: ARG001
    storage: InMemoryStorage,
) -> None:
    """Создание тега сбрасывает кэш - новый тег сразу виден."""
    cache.set(TAGS_CACHE_KEY, "stale", timeout=STALE_CACHE_TIMEOUT)
    service = CatalogService(storage=storage)
    before = service.list_tags()
    assert len(before) == 0
    Tag.objects.create(name="Завтрак", slug="breakfast")
    after = service.list_tags()
    assert len(after) == 1
    assert cache.get(TAGS_CACHE_KEY) is not None


def test_ingredient_invalidation_signal(
    db: None,  # noqa: ARG001
    storage: InMemoryStorage,
) -> None:
    """Создание ингредиента сбрасывает кэш поиска."""
    service = CatalogService(storage=storage)
    service.search_ingredients(
        command=SearchIngredientsCommand(
            page=DEFAULT_PAGE,
            limit=DEFAULT_LIMIT,
        ),
    )
    Ingredient.objects.create(name="Мука", measurement_unit="г")
    result = service.search_ingredients(
        command=SearchIngredientsCommand(
            page=DEFAULT_PAGE,
            limit=DEFAULT_LIMIT,
            name="ука",
        ),
    )
    assert result.count == 1
    reset_queries()
