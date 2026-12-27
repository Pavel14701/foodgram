"""Справочник тегов: идемпотентный upsert для обоих сидов."""

from foodgram.seeding.constants import DEFAULT_TAGS
from recipes.models import Tag


def upsert_tags(
    tags: tuple[tuple[str, str], ...] = DEFAULT_TAGS,
) -> list[str]:
    """Создаёт отсутствующие (по slug); возвращает имена созданных.

    Возвращаются именно созданные: команды печатают/считают только
    их, повторный сид - пустой список (идемпотентность).
    """
    created: list[str] = []
    for name, slug in tags:
        _, was_created = Tag.objects.get_or_create(
            slug=slug, defaults={"name": name}
        )
        if was_created:
            created.append(name)
    return created
