"""Строки состава и теги: резолв входных данных -> объекты моделей.

Всё, что превращает списки из команды (slug'и тегов, id ингредиентов с
необязательной группой взаимозаменяемости) в объекты БД с валидацией:
дубликаты, неизвестные ссылки и недоукомплектованные группы -> 400.
"""

import uuid
from http import HTTPStatus

from api.errors import DomainError
from api.generated.schemas import RecipeIngredientInput
from api.serialization import unset_to_none
from recipes.domain.constants import MIN_GROUP_ROWS, UUID_RE
from recipes.models import Ingredient, Tag


def resolve_tags(slugs: list[str]) -> list[Tag]:
    """Резолв slug -> Tag; несуществующий -> 400 loc=["tags"]."""
    tags = list(Tag.objects.filter(slug__in=slugs))
    if len(tags) != len(set(slugs)):
        raise DomainError(
            "unknown tag slug", loc=("tags",), status=HTTPStatus.BAD_REQUEST
        )
    return tags


def resolve_ingredients(
    items: list[RecipeIngredientInput],
) -> list[tuple[Ingredient, int, uuid.UUID | None]]:
    """Резолв id -> (ingredient, amount, group); дубликаты/несущ. -> 400.

    group - валидная uuid-строка или отсутствует; в одной группе должно
    быть >= 2 строки (иначе 400, loc=["ingredients"]).
    """
    seen: set[int] = set()
    groups: dict[uuid.UUID, int] = {}
    parsed_groups: list[uuid.UUID | None] = []
    for item in items:
        if item.id in seen:
            raise DomainError(
                "duplicate ingredient id",
                loc=("ingredients",),
                status=HTTPStatus.BAD_REQUEST,
            )
        seen.add(item.id)
        group = _parse_group_uuid(item)
        parsed_groups.append(group)
        if group is not None:
            groups[group] = groups.get(group, 0) + 1
    undersized = sorted(
        str(key) for key, count in groups.items() if count < MIN_GROUP_ROWS
    )
    if undersized:
        raise DomainError(
            "ingredient group needs at least 2 ingredients",
            loc=("ingredients",),
            status=HTTPStatus.BAD_REQUEST,
        )
    found: dict[int, Ingredient] = {
        ingredient.pk: ingredient
        for ingredient in Ingredient.objects.filter(id__in=seen)
    }
    if len(found) != len(seen):
        raise DomainError(
            "unknown ingredient id",
            loc=("ingredients",),
            status=HTTPStatus.BAD_REQUEST,
        )
    return [
        (found[item.id], item.amount, group)
        for item, group in zip(items, parsed_groups, strict=True)
    ]


def _parse_group_uuid(item: RecipeIngredientInput) -> uuid.UUID | None:
    """Group строки состава: отсутствует -> None; не uuid-строка -> 400."""
    raw_group = unset_to_none(item.group)
    if raw_group is None:
        return None
    if UUID_RE.fullmatch(raw_group) is None:
        raise DomainError(
            "invalid ingredient group uuid",
            loc=("ingredients",),
            status=HTTPStatus.BAD_REQUEST,
        )
    return uuid.UUID(raw_group)
