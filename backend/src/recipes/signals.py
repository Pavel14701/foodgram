"""Сигналы инвалидации кэша каталога (B1).

Константы и функции инвалидации — в ``recipes.cache`` (сигналы не
импортируют доменную логику; константы — общий слой приложения).
"""

from typing import Any

from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from recipes.cache import (
    TAGS_CACHE_KEY,
    invalidate_ingredients_cache,
)
from recipes.models import Ingredient, Tag


@receiver([post_save, post_delete], sender=Tag)
def invalidate_tags_cache(**_kwargs: Any) -> None:
    """Любое изменение тегов сбрасывает кэш справочника."""
    cache.delete(TAGS_CACHE_KEY)


@receiver([post_save, post_delete], sender=Ingredient)
def invalidate_ingredients(**_kwargs: Any) -> None:
    """Любое изменение ингредиентов сбрасывает кэш поиска."""
    invalidate_ingredients_cache()
