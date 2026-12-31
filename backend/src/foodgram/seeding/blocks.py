"""Блоки контента RecipeBlock из recipes.json.

Две формы данных: явный массив "blocks" (используется КАК ЕСТЬ -
порядок массива = order с 0, файлы грузятся в storage) и легаси
text+attachments (конвертируется в text/image/video_link блоки).
Блочные хелперы возвращают "создан?", чтобы order шёл без дыр:
нумерацию продолжают только реально созданные блоки. Фолбэк layout'а -
recipes.domain.blocks.normalize_layout: одна реализация "чужое/неизвестное
значение -> normal молча" для image- и gallery-блоков (API проверяет
строже - recipes.domain.blocks.resolve_layout).
"""

from collections.abc import Mapping
from typing import Any

from foodgram.seeding.reporter import SeedReporter
from foodgram.seeding.uploads import SeedFilesContext, upload_seed_file
from recipes.domain.blocks import normalize_layout
from recipes.models import (
    Recipe,
    RecipeBlock,
    RecipeGalleryItem,
)


def seed_blocks(
    recipe: Recipe,
    recipe_data: Mapping[str, Any],
    files_context: SeedFilesContext,
    reporter: SeedReporter,
) -> None:
    """Блоки контента рецепта из recipes.json.

    Есть непустой "blocks" - явный формат: используется КАК ЕСТЬ,
    legacy-конвертация text+attachments не выполняется. Нет "blocks" -
    легаси-форма: text -> text-блок, attachments -> image/video_link
    блоки.
    """
    blocks_data = recipe_data.get("blocks")
    if blocks_data:
        seed_explicit_blocks(recipe, blocks_data, files_context, reporter)
        return
    seed_legacy_blocks(recipe, recipe_data, files_context, reporter)


def seed_explicit_blocks(
    recipe: Recipe,
    blocks_data: list[dict[str, Any]],
    files_context: SeedFilesContext,
    reporter: SeedReporter,
) -> None:
    """Явные блоки recipes.json: порядок массива = order (с 0).

    kind=image - файл "file" (относительно data-dir) загружается в
    storage; layout РЕЛЕВАНТЕН для image и gallery, чужое/неизвестное
    значение молча заменяется на "normal" (сид не должен падать).
    kind=gallery - файлы из "items" + layout (вариант показа).
    Отсутствующий файл - предупреждение и пропуск блока; order у
    созданных блоков идёт без дыр.
    """
    next_order = 0
    for number, block_data in enumerate(blocks_data, start=1):
        kind = block_data.get("kind")
        block_created = False
        if kind == RecipeBlock.KIND_TEXT:
            block_created = _seed_block_text(
                recipe, block_data, next_order, reporter
            )
        elif kind == RecipeBlock.KIND_IMAGE:
            block_created = _seed_block_image(
                recipe,
                block_data,
                next_order,
                files_context,
                number,
                reporter=reporter,
            )
        elif kind == RecipeBlock.KIND_VIDEO_LINK:
            block_created = _seed_block_video_link(
                recipe, block_data, next_order, reporter
            )
        elif kind == RecipeBlock.KIND_GALLERY:
            block_created = _seed_block_gallery(
                recipe,
                block_data,
                next_order,
                files_context,
                number,
                reporter=reporter,
            )
        else:
            reporter.info(f"  неизвестный kind блока {kind!r} - пропущен")
        if block_created:
            next_order += 1


def seed_legacy_blocks(
    recipe: Recipe,
    recipe_data: Mapping[str, Any],
    files_context: SeedFilesContext,
    reporter: SeedReporter,
) -> None:
    """Блоки контента из легаси-формы recipes.json.

    "text" (если непустой) -> text-блок с order 0; "attachments"
    ([{kind: link, url} | {kind: image, file}]) -> video_link/image
    блоки, order продолжает нумерацию за text-блоком. Файл резолвится
    относительно data-dir и кладётся в storage под
    recipes/{author_id}/attachments/{recipe:03d}-{n}-{filename};
    отсутствующий файл - предупреждение, сид продолжается.
    """
    # attname author_id в django-stubs отсутствует (его резолвит
    # плагин mypy), поэтому pk кэшированного автора: у рецепта,
    # только что созданного сидом с author=..., объект автора
    # закэширован - обращения к БД нет.
    author_id = recipe.author.pk
    next_order = 0
    text = str(recipe_data.get("text", "") or "")
    if text:
        RecipeBlock.objects.create(
            recipe=recipe,
            kind=RecipeBlock.KIND_TEXT,
            text=text,
            order=next_order,
        )
        next_order += 1
    for number, attachment in enumerate(
        recipe_data.get("attachments", []) or [],
        start=1,
    ):
        kind = attachment.get("kind")
        if kind == "link":
            url = str(attachment.get("url") or "")
            if not url:
                reporter.info(
                    f"  у вложения {files_context.recipe_index:03d}-{number}"
                    " не указан url - пропущен",
                )
                continue
            RecipeBlock.objects.create(
                recipe=recipe,
                kind=RecipeBlock.KIND_VIDEO_LINK,
                url=url,
                order=next_order,
            )
            next_order += 1
            continue
        if kind != "image":
            reporter.info(f"  неизвестный kind вложения {kind!r} - пропущен")
            continue
        object_key = upload_seed_file(
            files_context,
            attachment.get("file"),
            author_id,
            str(number),
            reporter,
        )
        if object_key is None:
            continue
        RecipeBlock.objects.create(
            recipe=recipe,
            kind=RecipeBlock.KIND_IMAGE,
            object_key=object_key,
            order=next_order,
        )
        next_order += 1


def _seed_block_text(
    recipe: Recipe,
    block_data: dict[str, Any],
    order: int,
    reporter: SeedReporter,
) -> bool:
    """Создаёт text-блок из явных "blocks"; пустой text пропускается.

    Возвращает True, если блок создан.
    """
    text = str(block_data.get("text") or "")
    if not text:
        reporter.info(f"  text-блок (order {order}) без текста - пропущен")
        return False
    RecipeBlock.objects.create(
        recipe=recipe,
        kind=RecipeBlock.KIND_TEXT,
        text=text,
        order=order,
    )
    return True


def _seed_block_image(
    recipe: Recipe,
    block_data: dict[str, Any],
    order: int,
    files_context: SeedFilesContext,
    number: int,
    *,
    reporter: SeedReporter,
) -> bool:
    """Создаёт image-блок: файл из data-dir + layout (только у image).

    Неизвестный layout молча становится "normal"; файла нет -
    предупреждение, блок пропущен. Возвращает True, если блок создан.
    """
    object_key = upload_seed_file(
        files_context,
        block_data.get("file"),
        recipe.author.pk,
        str(number),
        reporter=reporter,
    )
    if object_key is None:
        return False
    RecipeBlock.objects.create(
        recipe=recipe,
        kind=RecipeBlock.KIND_IMAGE,
        object_key=object_key,
        order=order,
        layout=normalize_layout(
            block_data.get("layout"),
            RecipeBlock.KIND_IMAGE,
        ),
    )
    return True


def _seed_block_video_link(
    recipe: Recipe,
    block_data: dict[str, Any],
    order: int,
    reporter: SeedReporter,
) -> bool:
    """Создаёт video_link-блок из явных "blocks"; без url пропускается.

    Возвращает True, если блок создан.
    """
    url = str(block_data.get("url") or "")
    if not url:
        reporter.info(f"  video_link-блок (order {order}) без url - пропущен")
        return False
    RecipeBlock.objects.create(
        recipe=recipe,
        kind=RecipeBlock.KIND_VIDEO_LINK,
        url=url,
        order=order,
    )
    return True


def _seed_block_gallery(
    recipe: Recipe,
    block_data: dict[str, Any],
    order: int,
    files_context: SeedFilesContext,
    number: int,
    *,
    reporter: SeedReporter,
) -> bool:
    """Создаёт gallery-блок: строки RecipeGalleryItem из "items" + layout.

    Файлы загружаются в порядке массива (order строк - с 0); ни одного
    файла нет - блок пропускается. Layout (вариант показа: normal/
    strip/carousel/collage) чужое/неизвестное значение молча становится
    "normal". Возвращает True, если блок создан.
    """
    item_keys: list[str] = []
    for item_number, raw_file in enumerate(
        block_data.get("items") or [],
        start=1,
    ):
        item_key = upload_seed_file(
            files_context,
            raw_file,
            recipe.author.pk,
            f"{number}-{item_number}",
            reporter=reporter,
        )
        if item_key is not None:
            item_keys.append(item_key)
    if not item_keys:
        reporter.info(f"  gallery-блок (order {order}) без файлов - пропущен")
        return False
    gallery_block = RecipeBlock.objects.create(
        recipe=recipe,
        kind=RecipeBlock.KIND_GALLERY,
        order=order,
        layout=normalize_layout(
            block_data.get("layout"),
            RecipeBlock.KIND_GALLERY,
        ),
    )
    RecipeGalleryItem.objects.bulk_create(
        [
            RecipeGalleryItem(
                block=gallery_block,
                object_key=item_key,
                order=item_order,
            )
            for item_order, item_key in enumerate(item_keys)
        ],
    )
    return True
