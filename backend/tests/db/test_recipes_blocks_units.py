"""Юнит-тесты блоков контента: валидация payload'а и сохранение."""

import pytest

from api.errors import DomainError, ImageKeyForbidden, ImageKeyNotFound
from api.generated.schemas import RecipeBlockInput
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from recipes.domain.blocks import preview_text
from recipes.models import Recipe, RecipeBlock, RecipeGalleryItem
from recipes.services import blocks

pytestmark = pytest.mark.db

UUID_HEX = "12345678-1234-1234-1234-123456789abc"
SAMPLE_ORDER = 0
SECOND_ORDER = 1


def _attachment_key(user: User, ext: str = "png") -> str:
    """Валидный ключ вложения в префиксе пользователя."""
    return f"recipes/{user.pk}/attachments/{UUID_HEX}.{ext}"


def test_preview_text_joins_only_text_blocks() -> None:
    """Превью - тексты text-блоков через пустую строку, остальные мимо."""
    text_block = RecipeBlock(kind=RecipeBlock.KIND_TEXT, text="Раз")
    second_text = RecipeBlock(kind=RecipeBlock.KIND_TEXT, text="Два")
    image_block = RecipeBlock(kind=RecipeBlock.KIND_IMAGE)
    gallery_block = RecipeBlock(kind=RecipeBlock.KIND_GALLERY)
    prepared = [
        blocks.PreparedBlock(text_block, []),
        blocks.PreparedBlock(image_block, []),
        blocks.PreparedBlock(gallery_block, []),
        blocks.PreparedBlock(second_text, []),
    ]
    assert preview_text(prepared) == "Раз\n\nДва"


def test_preview_text_empty_without_text_blocks() -> None:
    """Без text-блоков превью пустое."""
    image_block = RecipeBlock(kind=RecipeBlock.KIND_IMAGE)
    prepared = [blocks.PreparedBlock(image_block, [])]
    assert preview_text(prepared) == ""


def test_resolve_blocks_text_block_ok(user: User) -> None:
    """text-блок: непустой текст сохраняется, order = индексу."""
    prepared = blocks.resolve_blocks(
        InMemoryStorage(),
        user,
        [RecipeBlockInput(kind="text", text="Тесто")],
    )
    assert prepared[0].block.kind == RecipeBlock.KIND_TEXT
    assert prepared[0].block.text == "Тесто"
    assert prepared[0].block.order == SAMPLE_ORDER
    assert prepared[0].gallery_items == []


def test_resolve_blocks_text_requires_text(user: User) -> None:
    """Пустой текст text-блока -> 400 loc=["blocks"]."""
    with pytest.raises(DomainError) as err_info:
        blocks.resolve_blocks(
            InMemoryStorage(),
            user,
            [RecipeBlockInput(kind="text", text="")],
        )
    assert err_info.value.loc == ["blocks"]


def test_resolve_blocks_video_link_requires_https(user: User) -> None:
    """video_link с http (не https) -> 400 loc=["blocks"]."""
    with pytest.raises(DomainError):
        blocks.resolve_blocks(
            InMemoryStorage(),
            user,
            [RecipeBlockInput(kind="video_link", url="http://x.example")],
        )


def test_resolve_blocks_video_link_ok(user: User) -> None:
    """video_link с https-url сохраняется как ссылка."""
    prepared = blocks.resolve_blocks(
        InMemoryStorage(),
        user,
        [RecipeBlockInput(kind="video_link", url="https://x.example")],
    )
    assert prepared[0].block.url == "https://x.example"


def test_resolve_blocks_gallery_requires_items(user: User) -> None:
    """Gallery без items -> 400 loc=["blocks"]."""
    with pytest.raises(DomainError):
        blocks.resolve_blocks(
            InMemoryStorage(),
            user,
            [RecipeBlockInput(kind="gallery")],
        )


def test_resolve_blocks_gallery_object_missing_400(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """gallery: ключ валиден, но объекта нет в storage -> ImageKeyNotFound."""
    with pytest.raises(ImageKeyNotFound) as err_info:
        blocks.resolve_blocks(
            storage,
            user,
            [RecipeBlockInput(kind="gallery", items=[_attachment_key(user)])],
        )
    assert err_info.value.loc == ["blocks"]


def test_resolve_blocks_gallery_ok(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """gallery: items -> строки галереи с order по индексу."""
    first_key = _attachment_key(user)
    second_key = _attachment_key(user, "jpg")
    for key in (first_key, second_key):
        storage.put(key=key, content=b"x", content_type="image/png")
    prepared = blocks.resolve_blocks(
        storage,
        user,
        [RecipeBlockInput(kind="gallery", items=[first_key, second_key])],
    )
    assert [row.object_key for row in prepared[0].gallery_items] == [
        first_key,
        second_key,
    ]
    assert [row.order for row in prepared[0].gallery_items] == [
        SAMPLE_ORDER,
        SECOND_ORDER,
    ]


def test_resolve_blocks_gallery_layout_variants(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """Gallery: layout strip/carousel/collage сохраняются в блок."""
    key = _attachment_key(user)
    storage.put(key=key, content=b"x", content_type="image/png")
    prepared = blocks.resolve_blocks(
        storage,
        user,
        [
            RecipeBlockInput(kind="gallery", items=[key], layout="strip"),
            RecipeBlockInput(kind="gallery", items=[key], layout="carousel"),
            RecipeBlockInput(kind="gallery", items=[key], layout="collage"),
        ],
    )
    assert [item.block.layout for item in prepared] == [
        RecipeBlock.LAYOUT_STRIP,
        RecipeBlock.LAYOUT_CAROUSEL,
        RecipeBlock.LAYOUT_COLLAGE,
    ]


def test_resolve_blocks_gallery_layout_default(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """Gallery без layout -> "normal"."""
    key = _attachment_key(user)
    storage.put(key=key, content=b"x", content_type="image/png")
    prepared = blocks.resolve_blocks(
        storage,
        user,
        [RecipeBlockInput(kind="gallery", items=[key])],
    )
    assert prepared[0].block.layout == RecipeBlock.LAYOUT_NORMAL


def test_resolve_blocks_gallery_foreign_layout_400(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """Gallery с layout из чужого набора (wide) -> 400 loc=["layout"]."""
    key = _attachment_key(user)
    storage.put(key=key, content=b"x", content_type="image/png")
    with pytest.raises(DomainError) as err_info:
        blocks.resolve_blocks(
            storage,
            user,
            [
                RecipeBlockInput(
                    kind="gallery",
                    items=[key],
                    layout="wide",
                ),
            ],
        )
    assert err_info.value.loc == ["layout"]
    assert err_info.value.status == DomainError.status


def test_resolve_blocks_image_foreign_layout_400(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """Image с layout из чужого набора (carousel) -> 400 loc=["layout"]."""
    key = _attachment_key(user)
    storage.put(key=key, content=b"x", content_type="image/png")
    with pytest.raises(DomainError) as err_info:
        blocks.resolve_blocks(
            storage,
            user,
            [
                RecipeBlockInput(
                    kind="image",
                    upload_key=key,
                    layout="carousel",
                ),
            ],
        )
    assert err_info.value.loc == ["layout"]
    assert err_info.value.status == DomainError.status


def test_resolve_blocks_text_layout_ignored(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """text-блок: layout игнорируется - хранится "normal"."""
    prepared = blocks.resolve_blocks(
        storage,
        user,
        [RecipeBlockInput(kind="text", text="Тесто", layout="wide")],
    )
    assert prepared[0].block.layout == RecipeBlock.LAYOUT_NORMAL


def test_resolve_blocks_image_requires_upload_key(user: User) -> None:
    """image-блок без upload_key -> 400 loc=["blocks"]."""
    with pytest.raises(DomainError) as err_info:
        blocks.resolve_blocks(
            InMemoryStorage(),
            user,
            [RecipeBlockInput(kind="image")],
        )
    assert "upload_key" in str(err_info.value)


def test_resolve_blocks_image_foreign_key_403(user: User) -> None:
    """Чужой префикс upload_key -> 403."""
    foreign_key = f"recipes/{user.pk + 1}/attachments/{UUID_HEX}.png"
    with pytest.raises(ImageKeyForbidden):
        blocks.resolve_blocks(
            InMemoryStorage(),
            user,
            [RecipeBlockInput(kind="image", upload_key=foreign_key)],
        )


def test_resolve_blocks_image_layout_default_and_explicit(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """image-блок: layout по умолчанию normal, переданный сохраняется."""
    key = _attachment_key(user)
    storage.put(key=key, content=b"x", content_type="image/png")
    prepared = blocks.resolve_blocks(
        storage,
        user,
        [
            RecipeBlockInput(kind="image", upload_key=key),
            RecipeBlockInput(
                kind="image",
                upload_key=key,
                layout="wide",
            ),
        ],
    )
    assert prepared[0].block.layout == RecipeBlock.LAYOUT_NORMAL
    assert prepared[1].block.layout == RecipeBlock.LAYOUT_WIDE


def test_resolve_blocks_video_layout_always_normal(
    user: User,
    storage: InMemoryStorage,
) -> None:
    """Layout релевантен только image: у video всегда normal."""
    key = _attachment_key(user, "mp4")
    storage.put(key=key, content=b"x", content_type="video/mp4")
    prepared = blocks.resolve_blocks(
        storage,
        user,
        [
            RecipeBlockInput(
                kind="video",
                upload_key=key,
                layout="wide",
            ),
        ],
    )
    assert prepared[0].block.layout == RecipeBlock.LAYOUT_NORMAL


def test_save_blocks_persists_gallery_rows(user: User) -> None:
    """save_blocks: блок и строки галереи получают pk и привязку."""
    recipe = Recipe.objects.create(
        author=user,
        name="Блины",
        image_key=f"recipes/{user.pk}/{UUID_HEX}.png",
        text="",
        cooking_time=10,
    )
    first_item = RecipeGalleryItem(
        object_key=_attachment_key(user),
        order=SAMPLE_ORDER,
    )
    second_item = RecipeGalleryItem(
        object_key=_attachment_key(user, "webp"),
        order=SECOND_ORDER,
    )
    prepared = [
        blocks.PreparedBlock(
            RecipeBlock(kind=RecipeBlock.KIND_GALLERY, order=SAMPLE_ORDER),
            [first_item, second_item],
        ),
    ]
    blocks.save_blocks(recipe, prepared)
    saved_block = RecipeBlock.objects.get(recipe=recipe)
    assert saved_block.pk is not None
    rows = list(saved_block.items.order_by("order"))
    assert [row.object_key for row in rows] == [
        _attachment_key(user),
        _attachment_key(user, "webp"),
    ]
    # Строки в БД - САМИ переданные инстансы: bulk_create ставит pk
    # на них (нужен триггеру AVIF-конвертации; см. save_blocks)
    assert first_item.pk is not None
    assert second_item.pk is not None
    assert first_item.block == saved_block
