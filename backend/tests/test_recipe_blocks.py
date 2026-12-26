"""Тесты блоковой модели контента рецепта (RecipeBlock).

Round-trip create → detail (порядок/виды/urls), gallery с items,
синхронизация денормализованного превью Recipe.text с text-блоками,
валидации payload'а (пустой blocks, чужой/несуществующий upload_key,
не-https url) и отсутствие blocks в списке.
"""

import json
from http import HTTPStatus
from typing import Any, Final

from django.test import Client

from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeGalleryItem,
    Tag,
)

SAMPLE_COOKING_TIME: Final[int] = 15
SAMPLE_AMOUNT: Final[int] = 100
IMAGE_KEY_HEX: Final[str] = "12345678-1234-1234-1234-123456789abc"
UPLOAD_KEY_HEX: Final[str] = "99998888-1234-1234-1234-123456789abc"
GALLERY_KEY_HEX: Final[str] = "55554444-1234-1234-1234-123456789abc"
VIDEO_URL: Final[str] = "https://www.youtube.com/watch?v=gKQHCU-8Hgw"
TOTAL_BLOCKS: Final[int] = 5
GALLERY_ITEMS: Final[int] = 2


def _image_key(user: User) -> str:
    return f"recipes/{user.pk}/{IMAGE_KEY_HEX}.png"


def _upload_key(
    user: User,
    hex_part: str = UPLOAD_KEY_HEX,
    ext: str = "jpg",
) -> str:
    return f"recipes/{user.pk}/attachments/{hex_part}.{ext}"


def _recipe_payload(
    *,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
    blocks: list[dict[str, object]],
) -> dict[str, object]:
    """Payload POST /api/v1/recipes/ по умолчанию (состав минимальный)."""
    return {
        "name": "Блоки",
        "image_key": _image_key(user),
        "tags": [tag.slug],
        "cooking_time": SAMPLE_COOKING_TIME,
        "ingredients": [{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
        "blocks": blocks,
    }


def _post_recipe(
    auth_client: Client,
    storage: InMemoryStorage,
    payload: dict[str, object],
) -> Any:
    """PUT картинки в storage + POST рецепта."""
    storage.put(
        key=str(payload["image_key"]),
        content=b"png",
        content_type="image/png",
    )
    return auth_client.post(
        "/api/v1/recipes/",
        data=json.dumps(payload),
        content_type="application/json",
    )


def test_block_round_trip_all_kinds(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """Create → detail: порядок, виды и payload всех пяти видов блоков."""
    image_key = _upload_key(user, ext="jpg")
    video_key = _upload_key(user, UPLOAD_KEY_HEX, "mp4")
    gallery_key = _upload_key(user, GALLERY_KEY_HEX, "webp")
    for key in (image_key, video_key, gallery_key):
        storage.put(key=key, content=b"x", content_type="image/jpeg")
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[
                {"kind": "text", "text": "Шаг 1"},
                {"kind": "image", "upload_key": image_key},
                {"kind": "video", "upload_key": video_key},
                {"kind": "video_link", "url": VIDEO_URL},
                {"kind": "gallery", "items": [image_key, gallery_key]},
            ],
        ),
    )
    assert response.status_code == HTTPStatus.CREATED
    created_blocks = response.json()["blocks"]
    assert len(created_blocks) == TOTAL_BLOCKS
    assert [block["kind"] for block in created_blocks] == [
        "text",
        "image",
        "video",
        "video_link",
        "gallery",
    ]
    assert [block["order"] for block in created_blocks] == [0, 1, 2, 3, 4]
    assert created_blocks[0]["text"] == "Шаг 1"
    assert created_blocks[1]["url"].endswith(".jpg")
    assert created_blocks[2]["url"].endswith(".mp4")
    assert created_blocks[3]["url"] == VIDEO_URL
    assert [
        gallery_item["order"] for gallery_item in created_blocks[4]["items"]
    ] == [0, 1]
    assert created_blocks[4]["items"][0]["url"].endswith(".jpg")
    assert created_blocks[4]["items"][1]["url"].endswith(".webp")
    assert RecipeBlock.objects.count() == TOTAL_BLOCKS
    assert RecipeGalleryItem.objects.count() == GALLERY_ITEMS

    recipe_id = response.json()["id"]
    detail = auth_client.get(f"/api/v1/recipes/{recipe_id}/").json()
    assert detail["blocks"] == created_blocks
    assert "text" in detail  # превью


def test_blocks_absent_in_list(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """Blocks — только в детальном ответе; в списке ключа нет."""
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[{"kind": "text", "text": "Готовить"}],
        ),
    ).json()
    detail = auth_client.get(f"/api/v1/recipes/{created['id']}/").json()
    assert len(detail["blocks"]) == 1
    listed = auth_client.get("/api/v1/recipes/").json()
    card = listed["page"]["object_list"][0]
    assert "blocks" not in card
    assert card["text"] == "Готовить"  # превью в списке остаётся


def test_preview_text_syncs_with_text_blocks(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """Превью — конкатенация текстов text-блоков через пустую строку."""
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[
                {"kind": "text", "text": "Первая часть"},
                {"kind": "video_link", "url": VIDEO_URL},
                {"kind": "text", "text": "Вторая часть"},
            ],
        ),
    ).json()
    assert created["text"] == "Первая часть\n\nВторая часть"

    patched = auth_client.patch(
        f"/api/v1/recipes/{created['id']}/",
        data=json.dumps(
            {"blocks": [{"kind": "text", "text": "Только новая"}]},
        ),
        content_type="application/json",
    )
    assert patched.status_code == HTTPStatus.OK
    assert patched.json()["text"] == "Только новая"
    recipe = Recipe.objects.get(pk=created["id"])
    assert recipe.text == "Только новая"


def test_create_empty_blocks_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """Пустой массив blocks при создании → 400."""
    storage.put(
        key=str(_image_key(user)),
        content=b"png",
        content_type="image/png",
    )
    response = auth_client.post(
        "/api/v1/recipes/",
        data=json.dumps(
            _recipe_payload(
                user=user,
                tag=tag,
                ingredient=ingredient,
                blocks=[],
            ),
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_patch_empty_blocks_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """Пустой массив blocks при PATCH → 400."""
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[{"kind": "text", "text": "Готовить"}],
        ),
    ).json()
    patched = auth_client.patch(
        f"/api/v1/recipes/{created['id']}/",
        data=json.dumps({"blocks": []}),
        content_type="application/json",
    )
    assert patched.status_code == HTTPStatus.BAD_REQUEST


def test_text_block_without_text_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """kind=text без text → 400 loc=["blocks"]."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[{"kind": "text"}],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["blocks"]


def test_gallery_block_without_items_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """kind=gallery без items → 400 loc=["blocks"]."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[{"kind": "gallery"}],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["blocks"]


def test_gallery_item_missing_object_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """upload_key строки галереи без объекта в storage → 400."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[
                {"kind": "gallery", "items": [_upload_key(user)]},
            ],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["blocks"]


def test_video_link_block_without_url_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """kind=video_link без url → 400."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[{"kind": "video_link"}],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_patch_gallery_replaces_items(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """PATCH gallery-блока заменяет строки галереи целиком."""
    old_key = _upload_key(user)
    new_key = _upload_key(user, GALLERY_KEY_HEX, "webp")
    storage.put(key=old_key, content=b"x", content_type="image/jpeg")
    storage.put(key=new_key, content=b"x", content_type="image/webp")
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredient=ingredient,
            blocks=[{"kind": "gallery", "items": [old_key]}],
        ),
    ).json()
    patched = auth_client.patch(
        f"/api/v1/recipes/{created['id']}/",
        data=json.dumps(
            {"blocks": [{"kind": "gallery", "items": [new_key, old_key]}]},
        ),
        content_type="application/json",
    )
    assert patched.status_code == HTTPStatus.OK
    items = patched.json()["blocks"][0]["items"]
    assert [gallery_item["order"] for gallery_item in items] == [0, 1]
    assert items[0]["url"].endswith(".webp")
    assert items[1]["url"].endswith(".jpg")
    assert RecipeGalleryItem.objects.count() == GALLERY_ITEMS
