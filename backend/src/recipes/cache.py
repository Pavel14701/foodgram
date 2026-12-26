"""Кэш-константы и инвалидация каталога (домен recipes).

Ключи и инвалидация — часть домена «каталог»: сигналы приложения
recipes сбрасывают кэш на каждый post_save/post_delete Tag/Ingredient,
CatalogService читает/пишет те же ключи. Отдельного приложения core
больше нет — общих «пустых» приложений-помощников не держим.
"""

from django.core.cache import cache

TAGS_CACHE_KEY = "catalog:tags:v1"
INGREDIENTS_VERSION_KEY = "catalog:ingredients:version"
INGREDIENTS_CACHE_KEY = "catalog:ingredients:v{version}:{query}"
TAGS_TTL_SECONDS = 3600
INGREDIENTS_TTL_SECONDS = 600


def invalidate_tags_cache() -> None:
    """Сбрасывает кэш тегов."""
    cache.delete(TAGS_CACHE_KEY)


def invalidate_ingredients_cache() -> None:
    """Инкремент версии: старые ключи per-query протухают сами."""
    raw_version = cache.get_or_set(INGREDIENTS_VERSION_KEY, default=1)
    version = int(str(raw_version))
    cache.set(INGREDIENTS_VERSION_KEY, version + 1, timeout=None)
