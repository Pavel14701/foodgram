"""Сброс кэша каталога (теги/ингредиенты)."""

from django.core.cache import cache
from django.core.management.base import BaseCommand

from recipes.repositories.cache import (
    TAGS_CACHE_KEY,
    invalidate_ingredients_cache,
)


class Command(BaseCommand):
    """python manage.py clear_catalog_cache - после ручных правок каталога."""

    help = "Сбрасывает кэш тегов и ингредиентов"  # noqa: VNE003

    def handle(self, *args: object, **options: object) -> None:
        """Удаляет ключи кэша каталога."""
        cache.delete(TAGS_CACHE_KEY)
        invalidate_ingredients_cache()
        self.stdout.write("Кэш каталога очищен.")
