"""Тесты обогащения рецептов: группы альтернатив и вложения."""

import json
from http import HTTPStatus
from typing import Any, Final
from unittest.mock import patch

from django.test import Client

from foodgram.infra.pdf import FpdfShoppingListRenderer
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeAttachment,
    RecipeIngredient,
    Tag,
)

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
    attachments: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    """Payload POST /api/v1/recipes/ по умолчанию."""
    payload: dict[str, object] = {
        "name": "Блины",
        "image_key": _image_key(user),
        "tags": [tag.slug],
        "cooking_time": SAMPLE_COOKING_TIME,
        "text": "Готовить",
        "ingredients": ingredients,
    }
    if attachments is not None:
        payload["attachments"] = attachments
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
    # кефир — только в alternatives молока, отдельной строкой НЕ отдаётся
    # в alternatives молока, отдельной строкой НЕ отдаётся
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
    """Group из одной строки → 400 (нужно ≥ 2)."""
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
    """Group не uuid-строка → 400."""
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
    # Кефир (альтернатива) в сводку не попал: у молока он — только «или»
    assert milk_line.amount == SAMPLE_AMOUNT
    assert [alt.name for alt in milk_line.alternatives] == ["Кефир"]
    flour_line = next(
        line for line in document.ingredients if line.name == "Мука"
    )
    assert flour_line.alternatives == ()


def test_create_with_attachments(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """Вложения создаются: объекты — публичный URL, link — сама ссылка."""
    attachment_key = _attachment_key(user)
    storage.put(key=attachment_key, content=b"jpg", content_type="image/jpeg")
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[
                {"kind": "image", "upload_key": attachment_key},
                {"kind": "link", "url": VIDEO_URL},
            ],
        ),
    )
    assert response.status_code == HTTPStatus.CREATED
    attachments = response.json()["attachments"]
    assert len(attachments) == ENRICHED_ATTACHMENTS
    assert attachments[0]["kind"] == "image"
    assert attachment_key in attachments[0]["url"]
    assert attachments[0]["order"] == 0
    assert attachments[1]["kind"] == "link"
    assert attachments[1]["url"] == VIDEO_URL
    assert attachments[1]["order"] == 1
    assert RecipeAttachment.objects.count() == ENRICHED_ATTACHMENTS


def test_detail_has_attachments_list_has_not(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """Attachments — только в детальном ответе; в списке ключа нет."""
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[{"kind": "link", "url": VIDEO_URL}],
        ),
    ).json()
    attachment_id = created["attachments"][0]["id"]
    detail = auth_client.get(f"/api/v1/recipes/{created['id']}/").json()
    assert detail["attachments"] == [
        {"id": attachment_id, "kind": "link", "url": VIDEO_URL, "order": 0},
    ]
    listed = auth_client.get("/api/v1/recipes/").json()
    card = listed["page"]["object_list"][0]
    assert "attachments" not in card


def test_patch_without_attachments_keeps_them(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """PATCH без attachments не трогает вложения."""
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[{"kind": "link", "url": VIDEO_URL}],
        ),
    ).json()
    patched = auth_client.patch(
        f"/api/v1/recipes/{created['id']}/",
        data=json.dumps({"cooking_time": SAMPLE_COOKING_TIME + 5}),
        content_type="application/json",
    )
    assert patched.status_code == HTTPStatus.OK
    assert len(patched.json()["attachments"]) == 1


def test_patch_replaces_attachments(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """PATCH с attachments заменяет список целиком."""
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
            attachments=[{"kind": "image", "upload_key": old_key}],
        ),
    ).json()
    patched = auth_client.patch(
        f"/api/v1/recipes/{created['id']}/",
        data=json.dumps(
            {"attachments": [{"kind": "video", "upload_key": new_key}]},
        ),
        content_type="application/json",
    )
    assert patched.status_code == HTTPStatus.OK
    attachments = patched.json()["attachments"]
    assert len(attachments) == 1
    assert attachments[0]["kind"] == "video"
    assert attachments[0]["url"].endswith(".mp4")


def test_video_attachment_without_upload_key_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """kind=video без upload_key → 400 loc=["attachments"]."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[{"kind": "video"}],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["attachments"]


def test_link_attachment_http_url_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """kind=link с не-https url → 400."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[{"kind": "link", "url": "http://example.com/v"}],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_link_attachment_without_url_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """kind=link без url → 400."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[{"kind": "link"}],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_foreign_attachment_prefix_403(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """upload_key с чужим префиксом → 403."""
    foreign_key = f"recipes/{user.pk + 1}/attachments/{ATTACHMENT_KEY_HEX}.jpg"
    storage.put(key=foreign_key, content=b"jpg", content_type="image/jpeg")
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[{"kind": "image", "upload_key": foreign_key}],
        ),
    )
    assert response.status_code == HTTPStatus.FORBIDDEN


def test_attachment_missing_object_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """upload_key без объекта в storage → 400 («перезагрузите файл»)."""
    response = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[
                {"kind": "image", "upload_key": _attachment_key(user)},
            ],
        ),
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["attachments"]


def test_delete_recipe_cascades_attachments(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """DELETE рецепта удаляет строки вложений каскадом."""
    created = _post_recipe(
        auth_client,
        storage,
        _recipe_payload(
            user=user,
            tag=tag,
            ingredients=[{"id": ingredient.pk, "amount": SAMPLE_AMOUNT}],
            attachments=[{"kind": "link", "url": VIDEO_URL}],
        ),
    ).json()
    recipe_id = created["id"]
    deleted = auth_client.delete(f"/api/v1/recipes/{recipe_id}/")
    assert deleted.status_code == HTTPStatus.NO_CONTENT
    assert RecipeAttachment.objects.filter(recipe_id=recipe_id).count() == 0
    assert not Recipe.objects.filter(pk=recipe_id).exists()
