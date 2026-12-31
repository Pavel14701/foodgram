"""Сид рецептов: Recipe + состав (строки с группами alternatives).

Превью Recipe.text - денормализация: у явных "blocks" собирается из их
text-блоков через пустую строку (как в API), у легаси-рецептов -
поле "text" как есть. Соединение текстов - общий recipes.domain.blocks.
join_preview (API-путь preview_text работает по prepared-блокам -
входы разные, но разделитель один).
"""

import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from django.contrib.auth import get_user_model

from foodgram.seeding.blocks import seed_blocks
from foodgram.seeding.ingredients import find_by_name
from foodgram.seeding.reporter import SeedReporter
from foodgram.seeding.uploads import (
    SeedFilesContext,
    SeedStorage,
    upload_cover_photo,
)
from media.services.enqueue import enqueue_avif
from recipes.domain.blocks import join_preview
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeGalleryItem,
    RecipeIngredient,
    Tag,
)


def seed_recipes(
    *,
    data_dir: Path,
    payload: Mapping[str, Any],
    storage: SeedStorage,
    reporter: SeedReporter,
) -> int:
    """Создаёт отсутствующие (по имени) рецепты; возвращает число.

    Порядок на рецепт фиксирован: обложка в storage -> Recipe -> теги ->
    строки состава -> блоки контента. Рецепты ссылаются на теги,
    ингредиенты и авторов, поэтому идут последними в seed_all. После
    записи ставятся задачи AVIF-конвертации (обложка + image-блоки +
    галереи) - как в API.
    """
    user_model = get_user_model()
    created = 0
    for index, recipe_data in enumerate(payload.get("recipes", []), start=1):
        if Recipe.objects.filter(name=recipe_data["name"]).exists():
            continue
        author = user_model.objects.get(email=recipe_data["author_email"])
        image_key = upload_cover_photo(
            data_dir=data_dir,
            storage=storage,
            author_id=author.pk,
            index=index,
            reporter=reporter,
        )
        recipe = Recipe.objects.create(
            name=recipe_data["name"],
            author=author,
            text=recipe_preview_text(recipe_data),
            cooking_time=recipe_data["cooking_time"],
            image_key=image_key,
        )
        slugs = recipe_data.get("tags", [])
        recipe.tags.set(Tag.objects.filter(slug__in=slugs))
        _seed_recipe_ingredients(recipe, recipe_data, reporter)
        seed_blocks(
            recipe,
            recipe_data,
            SeedFilesContext(
                data_dir=data_dir,
                storage=storage,
                recipe_index=index,
            ),
            reporter,
        )
        _enqueue_avif_conversions(recipe)
        created += 1
        reporter.info(f"рецепт: {recipe.name}")
    return created


def _enqueue_avif_conversions(recipe: Recipe) -> None:
    """AVIF-задачи свежесидированного рецепта: обложка/блоки/галереи.

    Блоки созданы моделями напрямую (save_blocks API не вызывается),
    поэтому ключи собираются запросом: kind=image без пустых ключей и
    все строки галерей рецепта. Пустая обложка (фото отсутствовало) -
    задачи нет.
    """
    enqueue_avif(
        model="recipe.image_key",
        pk=recipe.pk,
        key=recipe.image_key,
    )
    image_blocks = RecipeBlock.objects.filter(
        recipe=recipe,
        kind=RecipeBlock.KIND_IMAGE,
    ).exclude(object_key="")
    for block in image_blocks:
        if block.object_key:
            enqueue_avif(
                model="recipe_block.object_key",
                pk=block.pk,
                key=block.object_key,
            )
    gallery_items = RecipeGalleryItem.objects.filter(block__recipe=recipe)
    for item in gallery_items:
        enqueue_avif(
            model="recipe_gallery_item.object_key",
            pk=item.pk,
            key=item.object_key,
        )


def recipe_preview_text(recipe_data: dict[str, Any]) -> str:
    """Денормализованное превью Recipe.text при сиде.

    Есть явные "blocks" - превью собирается из их text-блоков через
    общий recipes.domain.blocks.join_preview (пустые тексты сохраняют
    разделители - поведение сида, прибито тестами), поле "text"
    recipes.json не читается; нет - легаси-поведение: значение поля
    "text" как есть.
    """
    blocks_data = recipe_data.get("blocks")
    if not blocks_data:
        return str(recipe_data.get("text", ""))
    return join_preview(
        str(block_data.get("text") or "")
        for block_data in blocks_data
        if block_data.get("kind") == RecipeBlock.KIND_TEXT
    )


def _seed_recipe_ingredients(
    recipe: Recipe,
    recipe_data: dict[str, Any],
    reporter: SeedReporter,
) -> None:
    """Состав рецепта; alternatives - строки одной группы (uuid4).

    Ингредиента нет в справочнике - строка пропускается с
    предупреждением (у альтернативы - с пометкой, как и раньше).
    Строка без name или amount пропускается с предупреждением: сид
    не должен падать из-за одной битой строки.
    """
    for ing in recipe_data.get("ingredients", []):
        name = str(ing.get("name") or "")
        amount = ing.get("amount")
        if not name or amount is None:
            reporter.info("  строка состава без name/amount - пропущена")
            continue
        ingredient = _resolve_ingredient(name, reporter)
        if ingredient is None:
            continue
        # Аннотация: без неё pyright выводит для or-фолбэка Unknown.
        alternatives: list[dict[str, Any]] = ing.get("alternatives") or []
        group = uuid.uuid4() if alternatives else None
        RecipeIngredient.objects.create(
            recipe=recipe,
            ingredient=ingredient,
            amount=amount,
            group=group,
        )
        for alternative in alternatives:
            _seed_alternative(recipe, alternative, group, reporter)


def _seed_alternative(
    recipe: Recipe,
    alternative: dict[str, Any],
    group: uuid.UUID | None,
    reporter: SeedReporter,
) -> None:
    """Строка-альтернатива группы состава; бита строка - пропуск."""
    name = str(alternative.get("name") or "")
    amount = alternative.get("amount")
    if not name or amount is None:
        reporter.info("  альтернатива без name/amount - пропущена")
        return
    alternative_ingredient = _resolve_ingredient(name, reporter)
    if alternative_ingredient is None:
        reporter.info(f"  нет ингредиента {name!r} (alternative) - пропущен")
        return
    RecipeIngredient.objects.create(
        recipe=recipe,
        ingredient=alternative_ingredient,
        amount=amount,
        group=group,
    )


def _resolve_ingredient(
    name: str,
    reporter: SeedReporter,
) -> Ingredient | None:
    """Ингредиент по имени; None - с предупреждением в консоль."""
    ingredient = find_by_name(name)
    if ingredient is None:
        reporter.info(f"  нет ингредиента {name!r} - пропущен")
    return ingredient
