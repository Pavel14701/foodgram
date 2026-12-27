"""Блоки контента рецепта: валидация payload'а и сохранение.

Сценарная часть прежнего recipes/blocks.py (чистые правила kind/layout
и превью - в recipes.domain.blocks). Валидация строит несохранённые
пары "блок + строки галереи" (PreparedBlock); сохраняет их save_blocks
- bulk_create внутри транзакции записи рецепта (recipes.services.
writes): сначала блок, чтобы получить pk, затем строки галереи.
Ключи kind=image|video проверяют recipes.services.uploads (схема) и
foodgram.infra.storage.keys (принадлежность/объект - общее с
аватарами).
"""

from api.errors import DomainError
from api.generated.schemas import RecipeBlockInput
from api.request import unset_to_none
from foodgram.infra.storage import ObjectStoragePort, keys
from foodgram.models import User
from media.services.enqueue import enqueue_avif
from recipes.domain.blocks import resolve_layout
from recipes.models import Recipe, RecipeBlock, RecipeGalleryItem
from recipes.services import uploads


class PreparedBlock:
    """Несохранённый блок контента (+ строки галереи для kind=gallery).

    Валидация payload'а строит эти пары; сохраняет их save_blocks
    (сначала блок - чтобы получить pk, затем строки галереи).
    """

    __slots__ = ("block", "gallery_items")

    def __init__(
        self,
        block: RecipeBlock,
        gallery_items: list[RecipeGalleryItem],
    ) -> None:
        self.block = block
        self.gallery_items = gallery_items


def resolve_blocks(
    storage: ObjectStoragePort,
    user: User,
    block_inputs: list[RecipeBlockInput],
) -> list[PreparedBlock]:
    """Валидация блоков -> несохранённые строки (order = индекс).

    kind=image|video: обязателен upload_key с префиксом
    recipes/{user_id}/attachments/ (чужой -> 403), объект должен быть в
    storage (нет -> 400). kind=video_link: обязателен https-url.
    kind=gallery: непустой items из таких же upload_key + layout из
    GALLERY_LAYOUTS (чужой набор -> 400 loc=["layout"]).
    kind=text: непустой markdown-текст.
    """
    prepared: list[PreparedBlock] = []
    for index, block_input in enumerate(block_inputs):
        kind = block_input.kind
        if kind == RecipeBlock.KIND_TEXT:
            prepared.append(_text_block(block_input, index))
            continue
        if kind == RecipeBlock.KIND_VIDEO_LINK:
            prepared.append(_video_link_block(block_input, index))
            continue
        if kind == RecipeBlock.KIND_GALLERY:
            prepared.append(
                _gallery_block(storage, user, block_input, index),
            )
            continue
        # kind=image|video - загруженный файл
        prepared.append(_file_block(storage, user, block_input, kind, index))
    return prepared


def save_blocks(recipe: Recipe, prepared_blocks: list[PreparedBlock]) -> None:
    """Привязывает блоки к рецепту и сохраняет (bulk_create).

    Сохраняет САМИ переданные инстансы (recipe + bulk_create ставит pk
    на них); строки галереи привязываются к сохранённому блоку. После
    сохранения ставит задачи AVIF-конвертации для image-блоков и
    элементов галерей (pk уже присвоены; on_commit откладывает .delay).
    """
    for prepared in prepared_blocks:
        prepared.block.recipe = recipe
    RecipeBlock.objects.bulk_create(
        [prepared.block for prepared in prepared_blocks]
    )
    for prepared in prepared_blocks:
        for gallery_item in prepared.gallery_items:
            gallery_item.block = prepared.block
    gallery_rows = [
        gallery_item
        for prepared in prepared_blocks
        for gallery_item in prepared.gallery_items
    ]
    if gallery_rows:
        RecipeGalleryItem.objects.bulk_create(gallery_rows)
    _enqueue_conversions(prepared_blocks)


def _enqueue_conversions(prepared_blocks: list[PreparedBlock]) -> None:
    """AVIF-задачи: image-блоки + элементы галерей (видео не конвертим)."""
    for prepared in prepared_blocks:
        block = prepared.block
        if block.kind == RecipeBlock.KIND_IMAGE and block.object_key:
            enqueue_avif(
                model="recipe_block.object_key",
                pk=block.pk,
                key=block.object_key,
            )
        for gallery_item in prepared.gallery_items:
            enqueue_avif(
                model="recipe_gallery_item.object_key",
                pk=gallery_item.pk,
                key=gallery_item.object_key,
            )


def _text_block(block_input: RecipeBlockInput, index: int) -> PreparedBlock:
    """text-блок: непустой markdown-текст."""
    text = unset_to_none(block_input.text) or ""
    if not text:
        raise DomainError(
            "text block requires text",
            loc=["blocks"],
            status=400,
        )
    return PreparedBlock(
        RecipeBlock(kind=RecipeBlock.KIND_TEXT, text=text, order=index),
        [],
    )


def _video_link_block(
    block_input: RecipeBlockInput,
    index: int,
) -> PreparedBlock:
    """video_link-блок: обязательна внешняя https-ссылка."""
    url = unset_to_none(block_input.url)
    if url is None or not url.startswith("https://"):
        raise DomainError(
            "video_link block requires an https url",
            loc=["blocks"],
            status=400,
        )
    return PreparedBlock(
        RecipeBlock(kind=RecipeBlock.KIND_VIDEO_LINK, url=url, order=index),
        [],
    )


def _gallery_block(
    storage: ObjectStoragePort,
    user: User,
    block_input: RecipeBlockInput,
    index: int,
) -> PreparedBlock:
    """gallery-блок: непустой items из ключей recipe_attachment + layout."""
    upload_keys = unset_to_none(block_input.items) or []
    if not upload_keys:
        raise DomainError(
            "gallery block requires items",
            loc=["blocks"],
            status=400,
        )
    for upload_key in upload_keys:
        uploads.check_block_key(user, upload_key)
        keys.require_object(storage, key=upload_key, loc="blocks")
    layout = resolve_layout(
        unset_to_none(block_input.layout),
        RecipeBlock.KIND_GALLERY,
    )
    gallery_items = [
        RecipeGalleryItem(object_key=upload_key, order=order)
        for order, upload_key in enumerate(upload_keys)
    ]
    return PreparedBlock(
        RecipeBlock(
            kind=RecipeBlock.KIND_GALLERY,
            order=index,
            layout=layout,
        ),
        gallery_items,
    )


def _file_block(
    storage: ObjectStoragePort,
    user: User,
    block_input: RecipeBlockInput,
    kind: str,
    index: int,
) -> PreparedBlock:
    """image/video-блок: upload_key (префикс/объект) + layout.

    layout РЕЛЕВАНТЕН только kind=image (не передан/пустой - дефолт
    "normal"; значение из чужого набора - 400 loc=["layout"]),
    у video - дефолт.
    """
    block_key = unset_to_none(block_input.upload_key)
    if block_key is None:
        raise DomainError(
            f"{kind} block requires upload_key",
            loc=["blocks"],
            status=400,
        )
    uploads.check_block_key(user, block_key)
    keys.require_object(storage, key=block_key, loc="blocks")
    layout = (
        resolve_layout(unset_to_none(block_input.layout), kind)
        if kind == RecipeBlock.KIND_IMAGE
        else RecipeBlock.LAYOUT_NORMAL
    )
    return PreparedBlock(
        RecipeBlock(
            kind=kind,
            object_key=block_key,
            order=index,
            layout=layout,
        ),
        [],
    )
