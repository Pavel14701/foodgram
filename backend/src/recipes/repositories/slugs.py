"""Slug тега: генерация с проверкой уникальности в БД.

Data-часть прежнего recipes/slugs.py (чистый транслит - в
recipes.domain.slugs): slug - транслит имени; пустой результат или
коллизия с уже занятым slug'ом разрешаются суффиксом uuid4.hex[:8].
Лимиты обрезки - recipes.domain.constants.
"""

import re
import uuid

from recipes.domain.constants import (
    TAG_SLUG_MAX_LENGTH,
    TAG_SLUG_SUFFIX_LENGTH,
)
from recipes.domain.slugs import transliterate
from recipes.models import Tag


def generate_tag_slug(name: str) -> str:
    """Slug тега: транслит имени; пустой/занятый -> суффикс uuid4.hex[:8]."""
    raw = transliterate(name)
    slug = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    if slug and not Tag.objects.filter(slug=slug).exists():
        return slug[:TAG_SLUG_MAX_LENGTH]
    suffix = uuid.uuid4().hex[:TAG_SLUG_SUFFIX_LENGTH]
    base = slug[: TAG_SLUG_MAX_LENGTH - TAG_SLUG_SUFFIX_LENGTH - 1]
    return f"{base}-{suffix}" if base else suffix
