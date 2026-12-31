"""Чистая агрегация списка покупок: сводные строки и состав рецептов.

Без ORM-доступа: на входе - уже загруженные строки RecipeIngredient,
на выходе - структуры порта из foodgram.infra.ports. Правила:

- одинаковые ингредиенты (название + единица) суммируются, сводка
  сортируется по алфавиту (casefold);
- взаимозаменяемые строки (общий group-UUID в рамках рецепта, основная
  - с меньшим pk) отдельной строкой не выделяются: их количество
  прилипает к основной строке группы и в PDF показывается после "или"
  серым курсивом.

Домен cart: ORM не трогает (на входе готовые строки), модель
RecipeIngredient нужна только в аннотациях - импорт под TYPE_CHECKING.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING
from uuid import UUID

from foodgram.infra.ports import IngredientAmount, ShoppingListIngredient

if TYPE_CHECKING:
    from recipes.models import RecipeIngredient


def summarize_ingredients(
    rows: Iterable[RecipeIngredient],
) -> tuple[ShoppingListIngredient, ...]:
    """Сводка корзины: суммирование и алфавитный порядок.

    Взаимозаменяемые ингредиенты (строки одного рецепта с общим
    group-UUID; основная - с меньшим pk) отдельной строкой не
    выделяются: их количество прилипает к основной строке группы и
    показывается в PDF после "или" серым курсивом.
    """
    primary_by_group: dict[tuple[int, UUID], RecipeIngredient] = {}
    # attname FK (recipe_id) в django-stubs отсутствует - его резолвит
    # только плагин mypy
    # (см. recipes.repositories.queries.recipe_ingredient_links).
    # int() печатает значение как чистый int для strict-pyright,
    # рантайм не меняется (pk-поля - целые); точечные ignores ниже.
    for row in rows:
        if row.group is not None:
            recipe_id = int(row.recipe_id)  # pyright: ignore
            primary_by_group.setdefault((recipe_id, row.group), row)
    totals: dict[tuple[str, str], int] = {}
    alternatives: dict[tuple[str, str], dict[tuple[str, str], int]] = {}
    for row in rows:
        key = _ingredient_key(row)
        group = row.group
        if group is not None:
            recipe_id = int(row.recipe_id)  # pyright: ignore
            primary = primary_by_group[(recipe_id, group)]
            if primary.pk != row.pk:
                primary_key = _ingredient_key(primary)
                bucket = alternatives.setdefault(primary_key, {})
                bucket[key] = bucket.get(key, 0) + int(row.amount)
                continue
        totals[key] = totals.get(key, 0) + int(row.amount)
    return tuple(
        ShoppingListIngredient(
            name=name,
            unit=unit,
            amount=amount,
            alternatives=_sorted_amounts(
                alternatives.get((name, unit), {}),
            ),
        )
        for (name, unit), amount in sorted(
            totals.items(),
            key=lambda item: item[0][0].casefold(),
        )
    )


def recipe_ingredients(
    rows: Iterable[RecipeIngredient],
) -> tuple[IngredientAmount, ...]:
    """Состав рецепта в исходном порядке строк.

    Альтернативы группы (общий group-UUID) прилипают к основной
    строке (меньший pk) и показываются в PDF после "или"; строки
    без альтернатив остаются простым IngredientAmount.
    """
    primary_by_group: dict[UUID, RecipeIngredient] = {}
    for row in rows:
        if row.group is not None:
            primary_by_group.setdefault(row.group, row)
    alternatives: dict[int, list[IngredientAmount]] = {}
    lines_by_pk: dict[int, IngredientAmount] = {}
    order: list[int] = []
    for row in rows:
        if row.group is not None:
            primary = primary_by_group[row.group]
            if primary.pk != row.pk:
                alternatives.setdefault(primary.pk, []).append(
                    _ingredient_amount(row)
                )
                continue
        lines_by_pk[row.pk] = _ingredient_amount(row)
        order.append(row.pk)
    lines: list[IngredientAmount] = []
    for pk in order:
        group_alternatives = tuple(alternatives.get(pk, ()))
        if group_alternatives:
            base = lines_by_pk[pk]
            lines.append(
                ShoppingListIngredient(
                    name=base.name,
                    unit=base.unit,
                    amount=base.amount,
                    alternatives=group_alternatives,
                )
            )
        else:
            lines.append(lines_by_pk[pk])
    return tuple(lines)


def _ingredient_key(row: RecipeIngredient) -> tuple[str, str]:
    """Ключ агрегации ингредиента: (название, единица измерения)."""
    return (
        str(row.ingredient.name),
        str(row.ingredient.measurement_unit),
    )


def _ingredient_amount(row: RecipeIngredient) -> IngredientAmount:
    """Ингредиент с количеством - элемент состава рецепта."""
    name, unit = _ingredient_key(row)
    return IngredientAmount(name=name, unit=unit, amount=int(row.amount))


def _sorted_amounts(
    bucket: Mapping[tuple[str, str], int],
) -> tuple[IngredientAmount, ...]:
    """Альтернативы строки: сортировка по алфавиту."""
    return tuple(
        IngredientAmount(
            name=alt_name,
            unit=alt_unit,
            amount=alt_amount,
        )
        for (alt_name, alt_unit), alt_amount in sorted(
            bucket.items(),
            key=lambda item: item[0][0].casefold(),
        )
    )
