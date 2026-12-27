"""Реестр "метка -> Django-модель + поле ключа" для обработки AVIF.

Метка (label) - стабильное имя модели/поля для Celery-задач и
enqueue-триггеров: "user.avatar_key", "recipe.image_key",
"recipe_block.object_key", "recipe_gallery_item.object_key". Модели
разрешаются при первом обращении (apps.get_model): модуль не импортирует модели
доменов, поэтому media и recipes/foodgram не создают циклов импорта,
а task-аргумент model остаётся строкой.

Сравнение "строка всё ещё ссылается на ключ" и CAS-обмен
(compare-and-swap: update с условием по прежнему значению поля) идут
через один queryset с фильтрами binding'а - у RecipeBlock это kind=image:
видео-блоки не конвертируются и в скан команды не попадают.
"""

import dataclasses
from collections.abc import Iterator
from typing import Any

from django.apps import apps
from django.db.models import Model, QuerySet

from media.domain.avif import AVIF_SUFFIX
from recipes.domain.blocks import KIND_IMAGE


@dataclasses.dataclass(frozen=True, slots=True)
class MediaBinding:
    """Привязка "метка -> модель, поле, фильтры строк-кандидатов"."""

    label: str
    app_label: str
    model_name: str
    field: str
    filters: tuple[tuple[str, str], ...] = ()


_BINDINGS: tuple[MediaBinding, ...] = (
    MediaBinding(
        label="user.avatar_key",
        app_label="foodgram",
        model_name="User",
        field="avatar_key",
    ),
    MediaBinding(
        label="recipe.image_key",
        app_label="recipes",
        model_name="Recipe",
        field="image_key",
    ),
    MediaBinding(
        label="recipe_block.object_key",
        app_label="recipes",
        model_name="RecipeBlock",
        field="object_key",
        filters=(("kind", KIND_IMAGE),),
    ),
    MediaBinding(
        label="recipe_gallery_item.object_key",
        app_label="recipes",
        model_name="RecipeGalleryItem",
        field="object_key",
    ),
)


def bindings() -> tuple[MediaBinding, ...]:
    """Все привязки обработчика (для сканов и глобальных проверок)."""
    return _BINDINGS


def get_binding(label: str) -> MediaBinding | None:
    """Привязка по метке; неизвестная метка - None (задача выходит)."""
    for binding in _BINDINGS:
        if binding.label == label:
            return binding
    return None


def queryset_of(binding: MediaBinding) -> QuerySet[Any]:
    """QuerySet модели привязки (с фильтрами binding.filters)."""
    model: type[Model] = apps.get_model(binding.app_label, binding.model_name)
    rows = model._default_manager.all()
    for name, value in binding.filters:
        rows = rows.filter(**{name: value})
    return rows


def row_references(binding: MediaBinding, *, pk: int, key: str) -> bool:
    """Строка pk всё ещё ссылается на ключ? (идемпотентность задачи)."""
    return bool(
        queryset_of(binding).filter(pk=pk, **{binding.field: key}).exists(),
    )


def swap_key(
    binding: MediaBinding,
    *,
    pk: int,
    key: str,
    target: str,
) -> int:
    """Compare-and-swap ключа: update, если поле всё ещё содержит key.

    Возвращает число обновлённых строк: 1 - обмен удался (оригинал
    можно удалять), 0 - пользователь тем временем заменил картинку.
    """
    return (
        queryset_of(binding)
        .filter(
            pk=pk,
            **{binding.field: key},
        )
        .update(**{binding.field: target})
    )


def key_referenced_anywhere(key: str) -> bool:
    """Ключ ссылается хотя бы из одной строки любой модели?

    Отложенное удаление оригинала проверяет это: ключи выдаются
    presign'ом по одному на загрузку, но клиент теоретически может
    передать один ключ дважды - тогда объект живёт, пока жива любая
    ссылка.
    """
    return any(
        queryset_of(binding).filter(**{binding.field: key}).exists()
        for binding in _BINDINGS
    )


def scannable_rows(binding: MediaBinding) -> Iterator[tuple[int, str]]:
    """Строки-кандидаты скана: ключ не .avif, не пустой и не NULL."""
    field = binding.field
    rows = (
        queryset_of(binding)
        .exclude(**{f"{field}__isnull": True})
        .exclude(**{field: ""})
        .exclude(**{f"{field}__endswith": AVIF_SUFFIX})
        .values_list("pk", field)
    )
    yield from rows
