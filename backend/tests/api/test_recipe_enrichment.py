"""Тесты обогащения рецептов: группы альтернатив и блоки контента."""

import json
from http import HTTPStatus
from typing import Any, Final
from unittest.mock import patch

import pytest
from django.test import Client

from foodgram.infra.pdf import FpdfShoppingListRenderer
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeIngredient,
    Tag,
)

pytestmark = pytest.mark.api

SAMPLE_COOKING_TIME: Final[int] = 15
SAMPLE_AMOUNT: Final[int] = 100
ALTERNATIVE_AMOUNT: Final[int] = 50
IMAGE_KEY_HEX: Final[str] = "12345678-1234-1234-1234-123456789abc"
ATTACHMENT_KEY_HEX: Final[str] = "99998888-1234-1234-1234-123456789abc"
GROUP_A_UUID: Final[str] = "5f0d8f6e-1c2b-4a3d-9e8f-0a1b2c3d4e5f"
GROUP_B_UUID: Final[str] = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
VIDEO_URL: Final[str] = "https://www.youtube.com/watch?v=gKQHCU-8Hgw"
RECIPE_ROWS_WITH_GROUP: Final[int] = 3
RECIPE_ROWS_TOTAL: Final[int] = 3
ENRICHED_ATTACHMENTS: Final[int] = 2


def _image_key(user: User) -> str:
    return f"recipes/{user.pk}/{IMAGE_KEY_HEX}.png"


def _attachment_key(user: User, ext: str = "jpg") -> str:
    return f"recipes/{user.pk}/attachments/{ATTACHMENT_KEY_HEX}.{ext}"


def _recipe_payload(
    *,
    user: User,
    tag: Tag,
    ingredients: list[dict[str, object]],
    blocks: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    """Payload POST /api/v1/recipes/ по умолчанию."""
    payload: dict[str, object] = {
        "name": "Блины",
        "image_key": _image_key(user),
        "tags": [tag.slug],
        "cooking_time": SAMPLE_COOKING_TIME,
        "ingredients": ingredients,
        "blocks": [{"kind": "text", "text": "Готовить"}],
    }
    if blocks is not None:
        payload["blocks"] = blocks
    return payload


def _post_recipe(
    client: Client,
    storage: InMemoryStorage,
    payload: dict[str, object],
    # _MonkeyPatchedWSGIResponse из заглушек не импортируется (type_check_only)
) -> Any:
    """PUT картинки в storage + POST рецепта."""
    storage.put(
        key=str(payload["image_key"]),
        content=b"png",
        content_type="image/png",
    )
    return client.post(
        "/api/v1/recipes/",
        data=json.dumps(payload),
        content_type="application/json",
    )


def test_create_with_group_returns_alternatives(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
) -> None:
    """Группа отдаётся одной строкой: primary с alternatives в ней."""
    milk = Ingredient.objects.create(name="Молоко", measurement_unit="мл")
    kefir = Ingredient.objects.create(name="Кефир", measurement_unit="мл")
    flour = Ingredient.objects.create(name="Мука", measurement_unit="г")
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[
                {"id": flour.pk, "amount": SAMPLE_AMOUNT},
                {
                    "id": milk.pk,
                    "amount": SAMPLE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
                {
                    "id": kefir.pk,
                    "amount": ALTERNATIVE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
            ],
        ),
    )
    assert response.status_code == HTTPStatus.CREATED
    rows = response.json()["ingredients"]
    rows_total = 2  # мука и primary группы (молоко)
    # кефир - только в alternatives молока, отдельной строкой не отдаётся
    # в alternatives молока, отдельной строкой не отдаётся
    assert len(rows) == rows_total
    assert rows[0]["id"] == flour.pk
    assert rows[0]["alternatives"] == []
    assert rows[1]["id"] == milk.pk
    assert rows[1]["alternatives"] == [
        {
            "id": kefir.pk,
            "name": "Кефир",
            "measurement_unit": "мл",
            "amount": ALTERNATIVE_AMOUNT,
        },
    ]


def test_detail_and_list_contain_alternatives(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
) -> None:
    """Альтернативы отдаются и в детальном просмотре, и в списке."""
    milk = Ingredient.objects.create(name="Молоко", measurement_unit="мл")
    kefir = Ingredient.objects.create(name="Кефир", measurement_unit="мл")
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[
                {
                    "id": milk.pk,
                    "amount": SAMPLE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
                {
                    "id": kefir.pk,
                    "amount": ALTERNATIVE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
            ],
        ),
    ).json()
    detail = auth_client.get(f"/api/v1/recipes/{created['id']}/").json()
    assert detail["ingredients"][0]["alternatives"] != []
    listing = auth_client.get("/api/v1/recipes/").json()
    listed = listing["page"]["object_list"][0]
    assert listed["ingredients"][0]["alternatives"] != []


def test_single_row_group_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """Group из одной строки -> 400 (нужно >= 2)."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[
                {
                    "id": ingredient.pk,
                    "amount": SAMPLE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
            ],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["ingredients"]


def test_invalid_group_uuid_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
) -> None:
    """Group не uuid-строка -> 400."""
    milk = Ingredient.objects.create(name="Молоко", measurement_unit="мл")
    kefir = Ingredient.objects.create(name="Кефир", measurement_unit="мл")
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[
                {
                    "id": milk.pk,
                    "amount": SAMPLE_AMOUNT,
                    "group": "not-a-uuid",
                },
                {
                    "id": kefir.pk,
                    "amount": SAMPLE_AMOUNT,
                    "group": "not-a-uuid",
                },
            ],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_patch_replaces_groups(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
) -> None:
    """PATCH с ingredients заменяет состав и группы целиком."""
    milk = Ingredient.objects.create(name="Молоко", measurement_unit="мл")
    kefir = Ingredient.objects.create(name="Кефир", measurement_unit="мл")
    flour = Ingredient.objects.create(name="Мука", measurement_unit="г")
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[
                {
                    "id": milk.pk,
                    "amount": SAMPLE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
                {
                    "id": kefir.pk,
                    "amount": ALTERNATIVE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
            ],
        ),
    ).json()
    recipe_id = created["id"]
    patched = auth_client.patch(
        f"/api/v1/recipes/{recipe_id}/",
        data=json.dumps(
            {
                "ingredients": [
                    {
                        "id": milk.pk,
                        "amount": SAMPLE_AMOUNT,
                        "group": GROUP_B_UUID,
                    },
                    {
                        "id": kefir.pk,
                        "amount": ALTERNATIVE_AMOUNT,
                        "group": GROUP_B_UUID,
                    },
                    {"id": flour.pk, "amount": SAMPLE_AMOUNT},
                ],
            },
        ),
        content_type="application/json",
    )
    assert patched.status_code == HTTPStatus.OK
    rows = patched.json()["ingredients"]
    flour_row = next(row for row in rows if row["id"] == flour.pk)
    assert flour_row["alternatives"] == []
    assert (
        RecipeIngredient.objects.filter(recipe_id=recipe_id).count()
        == RECIPE_ROWS_TOTAL
    )
    groups = {
        str(row["group"])
        for row in RecipeIngredient.objects.filter(
            recipe_id=recipe_id,
        ).values("group")
    }
    assert groups == {GROUP_B_UUID, "None"}


def test_cart_sums_only_primary_rows(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
) -> None:
    """Корзина суммирует только основные строки, не альтернативы."""
    milk = Ingredient.objects.create(name="Молоко", measurement_unit="мл")
    kefir = Ingredient.objects.create(name="Кефир", measurement_unit="мл")
    flour = Ingredient.objects.create(name="Мука", measurement_unit="г")
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[
                {"id": flour.pk, "amount": SAMPLE_AMOUNT},
                {
                    "id": milk.pk,
                    "amount": SAMPLE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
                {
                    "id": kefir.pk,
                    "amount": ALTERNATIVE_AMOUNT,
                    "group": GROUP_A_UUID,
                },
            ],
        ),
    ).json()
    auth_client.post(f"/api/v1/recipes/{created['id']}/shopping_cart/")
    with patch.object(
        FpdfShoppingListRenderer,
        "render",
        autospec=True,
        wraps=FpdfShoppingListRenderer.render,
    ) as render_spy:
        response = auth_client.get("/api/v1/recipes/download_shopping_cart/")
    assert response.status_code == HTTPStatus.OK
    document = render_spy.call_args.args[1]
    milk_line = next(
        line for line in document.ingredients if line.name == "Молоко"
    )
    # Кефир (альтернатива) в сводку не попал: у молока он - только "или"
    assert milk_line.amount == SAMPLE_AMOUNT
    assert [alt.name for alt in milk_line.alternatives] == ["Кефир"]
    flour_line = next(
        line for line in document.ingredients if line.name == "Мука"
    )
    assert flour_line.alternatives == ()


def test_patch_without_blocks_keeps_them(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """PATCH без blocks не трогает блоки (и превью text)."""
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            blocks=[
                {"kind": "text", "text": "Готовить"},
                {"kind": "video_link", "url": VIDEO_URL},
            ],
        ),
    ).json()
    patched = auth_client.patch(
        f"/api/v1/recipes/{created['id']}/",
        data=json.dumps({"cooking_time": SAMPLE_COOKING_TIME + 5}),
        content_type="application/json",
    )
    assert patched.status_code == HTTPStatus.OK
    assert len(patched.json()["blocks"]) == ENRICHED_ATTACHMENTS
    assert patched.json()["text"] == "Готовить"


def test_patch_replaces_blocks(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """PATCH с blocks заменяет список целиком (старые блоки удаляются)."""
    old_key = _attachment_key(user)
    new_key = _attachment_key(user, ext="mp4")
    storage.put(key=old_key, content=b"x", content_type="image/jpeg")
    storage.put(key=new_key, content=b"x", content_type="video/mp4")
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            blocks=[
                {"kind": "text", "text": "Готовить"},
                {"kind": "image", "upload_key": old_key},
            ],
        ),
    ).json()
    patched = auth_client.patch(
        f"/api/v1/recipes/{created['id']}/",
        data=json.dumps(
            {"blocks": [{"kind": "video", "upload_key": new_key}]},
        ),
        content_type="application/json",
    )
    assert patched.status_code == HTTPStatus.OK
    blocks = patched.json()["blocks"]
    assert len(blocks) == 1
    assert blocks[0]["kind"] == "video"
    assert blocks[0]["url"].endswith(".mp4")
    assert RecipeBlock.objects.filter(recipe_id=created["id"]).count() == 1


def test_foreign_block_prefix_403(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """upload_key блока с чужим префиксом -> 403."""
    foreign_key = f"recipes/{user.pk + 1}/attachments/{ATTACHMENT_KEY_HEX}.jpg"
    storage.put(key=foreign_key, content=b"jpg", content_type="image/jpeg")
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            blocks=[{"kind": "image", "upload_key": foreign_key}],
        ),
    )
    assert response.status_code == HTTPStatus.FORBIDDEN


def test_block_missing_object_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """upload_key блока без объекта в storage -> 400 loc=["blocks"]."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            blocks=[
                {"kind": "image", "upload_key": _attachment_key(user)},
            ],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["blocks"]


def test_video_block_without_upload_key_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """kind=video без upload_key -> 400 loc=["blocks"]."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            blocks=[{"kind": "video"}],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["blocks"]


def test_video_link_block_http_url_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """kind=video_link с не-https url -> 400."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            blocks=[{"kind": "video_link", "url": "http://example.com/v"}],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_delete_recipe_cascades_blocks(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """DELETE рецепта удаляет блоки (и строки галерей) каскадом."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            blocks=[{"kind": "video_link", "url": VIDEO_URL}],
        ),
    ).json()
    recipe_id = response["id"]
    deleted = auth_client.delete(f"/api/v1/recipes/{recipe_id}/")
    assert deleted.status_code == HTTPStatus.NO_CONTENT
    assert RecipeBlock.objects.filter(recipe_id=recipe_id).count() == 0
    assert not Recipe.objects.filter(pk=recipe_id).exists()
