"""Сигналы инвалидации кэша каталога (B1).

Константы и функции инвалидации - в ``recipes.repositories.cache``
(сигналы не импортируют доменную логику; кэш - слой repositories).
"""

from typing import Any

from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from recipes.models import Ingredient, Tag
from recipes.repositories.cache import (
    TAGS_CACHE_KEY,
    invalidate_ingredients_cache,
)


@receiver((post_save, post_delete), sender=Tag)
def invalidate_tags_cache(**_kwargs: Any) -> None:
    """Любое изменение тегов сбрасывает кэш справочника."""
    cache.delete(TAGS_CACHE_KEY)


@receiver((post_save, post_delete), sender=Ingredient)
def invalidate_ingredients(**_kwargs: Any) -> None:
    """Любое изменение ингредиентов сбрасывает кэш поиска."""
    invalidate_ingredients_cache()
