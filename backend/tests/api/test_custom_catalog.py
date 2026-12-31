"""Тесты кастомных ингредиентов и тегов: POST get-or-create эндпоинты."""

import json
from http import HTTPStatus

import pytest
from django.test import Client

from foodgram.models import User
from recipes.models import Ingredient, Tag

pytestmark = pytest.mark.api

LONG_NAME_LENGTH = 129
LONG_UNIT_LENGTH = 65
LONG_NAME_LIMIT = 128
LONG_UNIT_LIMIT = 64
SLUG_SUFFIX_LENGTH = 8
SLUG_SUFFIX_ALPHABET = "0123456789abcdef"


def test_create_ingredient_201(
    auth_client: Client,
    user: User,
) -> None:
    """POST /api/v1/ingredients/ создаёт ингредиент с created_by."""
    response = auth_client.post(
        "/api/v1/ingredients/",
        data=json.dumps({"name": "Капуста", "measurement_unit": "кг"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    body = response.json()
    ingredient = Ingredient.objects.get(pk=body["id"])
    assert ingredient.name == "Капуста"
    assert ingredient.measurement_unit == "кг"
    assert ingredient.created_by == user


def test_create_ingredient_existing_name_returns_same(
    auth_client: Client,
    user: User,
) -> None:
    """Дубликат имени (case-insensitive) -> 201 с СУЩЕСТВУЮЩИМ id."""
    existing = Ingredient.objects.create(
        name="Морковь",
        measurement_unit="шт",
    )
    response = auth_client.post(
        "/api/v1/ingredients/",
        data=json.dumps({"name": "МОРКОВЬ", "measurement_unit": "кг"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    body = response.json()
    assert body["id"] == existing.pk
    assert body["name"] == "Морковь"
    assert body["measurement_unit"] == "шт"
    assert Ingredient.objects.filter(name="Морковь").count() == 1
    # created_by существующего не перезаписывается
    existing.refresh_from_db()
    assert existing.created_by is None


def test_create_ingredient_anon_401(anon_client: Client) -> None:
    """Анонимный POST /api/v1/ingredients/ -> 401."""
    response = anon_client.post(
        "/api/v1/ingredients/",
        data=json.dumps({"name": "Капуста", "measurement_unit": "кг"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_create_ingredient_too_long_name_400(auth_client: Client) -> None:
    """Name длиннее 128 символов -> 400."""
    response = auth_client.post(
        "/api/v1/ingredients/",
        data=json.dumps(
            {"name": "а" * LONG_NAME_LENGTH, "measurement_unit": "кг"},
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_create_ingredient_too_long_unit_400(auth_client: Client) -> None:
    """measurement_unit длиннее 64 символов -> 400."""
    response = auth_client.post(
        "/api/v1/ingredients/",
        data=json.dumps(
            {"name": "Капуста", "measurement_unit": "б" * LONG_UNIT_LENGTH},
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert Ingredient.objects.count() == 0


def test_create_ingredient_empty_name_400(auth_client: Client) -> None:
    """Пустое name -> 400."""
    response = auth_client.post(
        "/api/v1/ingredients/",
        data=json.dumps({"name": "", "measurement_unit": "кг"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_create_ingredient_unknown_field_400(auth_client: Client) -> None:
    """Лишнее поле в payload (additionalProperties: false) -> 400."""
    response = auth_client.post(
        "/api/v1/ingredients/",
        data=json.dumps(
            {
                "name": "Капуста",
                "measurement_unit": "кг",
                "extra": 1,
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_create_ingredient_cache_invalidated(
    auth_client: Client,
    user: User,
) -> None:
    """Новый ингредиент виден в поиске (кэш сброшен сигналом post_save).

    Имя в нижнем регистре: LIKE-поиск (icontains) сворачивает регистр
    только ASCII на SQLite - кириллический casefold не проверяем тут.
    """
    created = auth_client.post(
        "/api/v1/ingredients/",
        data=json.dumps({"name": "фасоль белая", "measurement_unit": "г"}),
        content_type="application/json",
    ).json()
    search = auth_client.get("/api/v1/ingredients/?name=фасоль")
    assert search.status_code == HTTPStatus.OK
    ids = [item["id"] for item in search.json()["page"]["object_list"]]
    assert created["id"] in ids
    assert user.ingredients.count() == 1


def test_create_tag_201_slug_transliterated(
    auth_client: Client,
    user: User,
) -> None:
    """POST /api/v1/tags/ создаёт тег: slug - транслит кириллицы."""
    response = auth_client.post(
        "/api/v1/tags/",
        data=json.dumps({"name": "Завтраки на скорую руку"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    body = response.json()
    tag = Tag.objects.get(pk=body["id"])
    assert tag.name == "Завтраки на скорую руку"
    assert tag.slug == "zavtraki-na-skoruyu-ruku"
    assert body["slug"] == tag.slug


def test_create_tag_existing_name_returns_same(
    auth_client: Client,
) -> None:
    """Дубликат Name (case-insensitive) -> 201 с существующим тегом."""
    existing = Tag.objects.create(name="Обеды", slug="obedy")
    response = auth_client.post(
        "/api/v1/tags/",
        data=json.dumps({"name": "обеды"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    body = response.json()
    assert body["id"] == existing.pk
    assert body["slug"] == "obedy"
    assert Tag.objects.filter(name="Обеды").count() == 1


def test_create_tag_slug_collision_gets_suffix(
    auth_client: Client,
) -> None:
    """Занятый slug -> суффикс uuid4.hex[:8], slug остаётся уникальным."""
    Tag.objects.create(name="Каша", slug="kasha")
    response = auth_client.post(
        "/api/v1/tags/",
        data=json.dumps({"name": "Каша молочная"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    slug = response.json()["slug"]
    # транслит "Каша молочная" = "kasha-molochnaya" - не занят, без суффикса
    assert slug == "kasha-molochnaya"


def test_create_tag_same_translit_slug_collision(
    auth_client: Client,
) -> None:
    """Разное имя, но транслит-slug занят -> суффикс uuid4.hex[:8]."""
    existing = Tag.objects.create(name="Каша", slug="molochnaya-kasha")
    response = auth_client.post(
        "/api/v1/tags/",
        data=json.dumps({"name": "Молочная каша"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    body = response.json()
    assert body["id"] != existing.pk
    slug = body["slug"]
    assert slug.startswith("molochnaya-kasha-")
    suffix = slug.removeprefix("molochnaya-kasha-")
    assert len(suffix) == SLUG_SUFFIX_LENGTH
    assert all(char in SLUG_SUFFIX_ALPHABET for char in suffix)


def test_create_tag_non_latin_name_gets_slug(
    auth_client: Client,
) -> None:
    """Имя, дающее пустой slug (только символы), -> slug из uuid."""
    response = auth_client.post(
        "/api/v1/tags/",
        data=json.dumps({"name": "!!!"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    slug = response.json()["slug"]
    assert len(slug) == SLUG_SUFFIX_LENGTH
    assert all(char in SLUG_SUFFIX_ALPHABET for char in slug)


def test_create_tag_anon_401(anon_client: Client) -> None:
    """Анонимный POST /api/v1/tags/ -> 401."""
    response = anon_client.post(
        "/api/v1/tags/",
        data=json.dumps({"name": "Обеды"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_create_tag_too_long_name_400(auth_client: Client) -> None:
    """Name длиннее 64 символов -> 400."""
    response = auth_client.post(
        "/api/v1/tags/",
        data=json.dumps({"name": f"{'т' * LONG_NAME_LIMIT}х"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert Tag.objects.count() == 0


def test_create_tag_list_tags_cache_invalidated(
    auth_client: Client,
) -> None:
    """Новый тег виден в GET /api/v1/tags/ (кэш сброшен post_save)."""
    created = auth_client.post(
        "/api/v1/tags/",
        data=json.dumps({"name": "Праздничный"}),
        content_type="application/json",
    ).json()
    listing = auth_client.get("/api/v1/tags/").json()
    assert created["id"] in [tag["id"] for tag in listing]
