"""Покрытие оставшихся сценариев OpenAPI-контракта."""

import json
from http import HTTPStatus
from typing import Any
from unittest.mock import patch

import pytest
from django.conf import settings
from django.test import Client

from foodgram.infra.pdf import FpdfShoppingListRenderer
from foodgram.infra.ports import (
    IngredientAmount,
    ShoppingListDocument,
    ShoppingListIngredient,
    ShoppingListRecipe,
)
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeIngredient,
    Tag,
)
from tests.support.factories import RecipeFactory

pytestmark = pytest.mark.contract

UPDATED_COOKING_TIME = 45
SUBSCRIPTIONS_TOTAL_AUTHORS = 2
SUBSCRIPTIONS_PAGE_LIMIT = 1
SUBSCRIPTIONS_RECIPES_LIMIT = 1
RECIPE_COOKING_TIME = 20
RECIPE_INGREDIENT_AMOUNT = 200
SECOND_RECIPE_COOKING_TIME = 30
SECOND_RECIPE_FLOUR_AMOUNT = 150
EXPECTED_TOTAL_FLOUR_AMOUNT = 350


def test_patch_recipe_partial_preserves_unset_fields(
    auth_client: Client,
    recipe: Recipe,
) -> None:
    """PATCH обновляет только переданные поля, не затирая остальные."""
    response = auth_client.patch(
        f"/api/v1/recipes/{recipe.pk}/",
        data=json.dumps({"cooking_time": UPDATED_COOKING_TIME}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert body["cooking_time"] == UPDATED_COOKING_TIME
    assert body["name"] == recipe.name
    assert body["text"] == recipe.text


def test_patch_recipe_foreign_author_forbidden(
    anon_client: Client,
    another_token_for: str,
    recipe: Recipe,
) -> None:
    """Чужой пользователь получает 403 при PATCH рецепта."""
    response = anon_client.patch(
        f"/api/v1/recipes/{recipe.pk}/",
        data=json.dumps({"name": "Чужая правка"}),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {another_token_for}",
    )
    assert response.status_code == HTTPStatus.FORBIDDEN


def test_patch_recipe_updates_image_tags_and_ingredients(  # noqa: PLR0917
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    recipe: Recipe,
    tag: Tag,
    ingredient: Ingredient,
) -> None:
    """PATCH заменяет image_key, теги и ингредиенты целиком."""
    new_key = f"recipes/{user.pk}/abcdef12-1234-1234-1234-123456789abc.png"
    storage.put(key=new_key, content=b"png", content_type="image/png")
    response = auth_client.patch(
        f"/api/v1/recipes/{recipe.pk}/",
        data=json.dumps(
            {
                "image_key": new_key,
                "tags": [tag.slug],
                "ingredients": [
                    {
                        "id": ingredient.pk,
                        "amount": SECOND_RECIPE_FLOUR_AMOUNT,
                    },
                ],
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert new_key in body["image"]
    assert body["ingredients"][0]["amount"] == SECOND_RECIPE_FLOUR_AMOUNT


def test_public_user_schemas_do_not_expose_email(
    auth_client: Client,
    another_user: User,
) -> None:
    """UserPublicOut в списке и карточке не содержит поле email."""
    list_response = auth_client.get("/api/v1/users/")
    assert list_response.status_code == HTTPStatus.OK
    users = list_response.json()["page"]["object_list"]
    assert len(users) >= SUBSCRIPTIONS_TOTAL_AUTHORS
    for item in users:
        assert "email" not in item

    detail_response = auth_client.get(f"/api/v1/users/{another_user.pk}/")
    assert detail_response.status_code == HTTPStatus.OK
    assert "email" not in detail_response.json()

    me_response = auth_client.get("/api/v1/users/me/")
    assert me_response.status_code == HTTPStatus.OK
    assert "email" in me_response.json()


def test_list_subscriptions_pagination_and_recipes_limit(
    auth_client: Client,
    user: User,
    another_user: User,
) -> None:
    """GET /api/v1/users/subscriptions/ уважает limit и recipes_limit."""
    third_author = User.objects.create_user(
        email="third@example.com",
        password="secret-pass-1",
        username="third",
        first_name="Третий",
        last_name="Автор",
    )
    for _ in range(2):
        RecipeFactory(author=another_user)
    RecipeFactory(author=third_author)

    auth_client.post(f"/api/v1/users/{another_user.pk}/subscribe/")
    auth_client.post(f"/api/v1/users/{third_author.pk}/subscribe/")

    response = auth_client.get(
        "/api/v1/users/subscriptions/"
        f"?limit={SUBSCRIPTIONS_PAGE_LIMIT}"
        f"&recipes_limit={SUBSCRIPTIONS_RECIPES_LIMIT}",
    )
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert body["count"] == SUBSCRIPTIONS_TOTAL_AUTHORS
    items = body["page"]["object_list"]
    assert len(items) == SUBSCRIPTIONS_PAGE_LIMIT
    assert len(items[0]["recipes"]) <= SUBSCRIPTIONS_RECIPES_LIMIT
    assert "email" not in items[0]


def test_authenticated_favorited_and_cart_filters(
    auth_client: Client,
    user: User,
    recipe: Recipe,
) -> None:
    """Фильтры is_favorited=1 и is_in_shopping_cart=1 отбирают отмеченное."""
    other_recipe = RecipeFactory(author=user)
    auth_client.post(f"/api/v1/recipes/{recipe.pk}/favorite/")
    auth_client.post(f"/api/v1/recipes/{other_recipe.pk}/shopping_cart/")

    fav_response = auth_client.get("/api/v1/recipes/?is_favorited=1")
    assert fav_response.status_code == HTTPStatus.OK
    fav_page: dict[str, Any] = fav_response.json()["page"]
    fav_ids = [item["id"] for item in fav_page["object_list"]]
    assert fav_ids == [recipe.pk]

    cart_response = auth_client.get("/api/v1/recipes/?is_in_shopping_cart=1")
    assert cart_response.status_code == HTTPStatus.OK
    cart_page: dict[str, Any] = cart_response.json()["page"]
    cart_ids = [item["id"] for item in cart_page["object_list"]]
    assert cart_ids == [other_recipe.pk]


def test_download_shopping_cart_sums_duplicate_ingredients(
    auth_client: Client,
    user: User,
    recipe: Recipe,
    ingredient: Ingredient,
) -> None:
    """Одинаковый ингредиент из двух рецептов суммируется в выгрузке."""
    second_recipe = Recipe.objects.create(
        author=user,
        name="Оладьи",
        image_key=(
            f"recipes/{user.pk}/00000000-0000-0000-0000-000000000002.png"
        ),
        text="Перемешать и испечь",
        cooking_time=SECOND_RECIPE_COOKING_TIME,
    )
    RecipeIngredient.objects.create(
        recipe=second_recipe,
        ingredient=ingredient,
        amount=SECOND_RECIPE_FLOUR_AMOUNT,
    )

    auth_client.post(f"/api/v1/recipes/{recipe.pk}/shopping_cart/")
    auth_client.post(f"/api/v1/recipes/{second_recipe.pk}/shopping_cart/")

    with patch.object(
        FpdfShoppingListRenderer,
        "render",
        autospec=True,
        wraps=FpdfShoppingListRenderer.render,
    ) as render_spy:
        response = auth_client.get("/api/v1/recipes/download_shopping_cart/")

    assert response.status_code == HTTPStatus.OK
    assert response["Content-Type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")
    render_spy.assert_called_once()
    rendered_document = render_spy.call_args.args[1]
    assert rendered_document == ShoppingListDocument(
        owner_username="u",
        owner_email="u@example.com",
        ingredients=(
            ShoppingListIngredient(
                name="Мука",
                unit="г",
                amount=EXPECTED_TOTAL_FLOUR_AMOUNT,
            ),
        ),
        recipes=(
            ShoppingListRecipe(
                name="Блины",
                author="u",
                cooking_time=RECIPE_COOKING_TIME,
                ingredients=(
                    IngredientAmount(
                        name="Мука",
                        unit="г",
                        amount=RECIPE_INGREDIENT_AMOUNT,
                    ),
                ),
                public_url=(f"{settings.BASE_URL}/recipes/{recipe.pk}/"),
            ),
            ShoppingListRecipe(
                name="Оладьи",
                author="u",
                cooking_time=SECOND_RECIPE_COOKING_TIME,
                ingredients=(
                    IngredientAmount(
                        name="Мука",
                        unit="г",
                        amount=SECOND_RECIPE_FLOUR_AMOUNT,
                    ),
                ),
                public_url=(
                    f"{settings.BASE_URL}/recipes/{second_recipe.pk}/"
                ),
            ),
        ),
    )


def test_update_me_toggles_mailouts_enabled(
    auth_client: Client,
    user: User,
) -> None:
    """PATCH /users/me/ с {mailouts_enabled: false}: 200 и флаг в ответе."""
    assert user.mailouts_enabled is True
    response = auth_client.patch(
        "/api/v1/users/me/",
        data=json.dumps({"mailouts_enabled": False}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    body: dict[str, Any] = response.json()
    assert body["mailouts_enabled"] is False
    assert body["email"] == user.email
    user.refresh_from_db()
    assert user.mailouts_enabled is False

    back = auth_client.patch(
        "/api/v1/users/me/",
        data=json.dumps({"mailouts_enabled": True}),
        content_type="application/json",
    )
    assert back.status_code == HTTPStatus.OK
    assert back.json()["mailouts_enabled"] is True


def test_update_me_empty_object_is_noop(
    auth_client: Client,
    user: User,
) -> None:
    """Пустой объект {}: 200 с профилем без изменений."""
    response = auth_client.patch(
        "/api/v1/users/me/",
        data=json.dumps({}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    assert response.json()["mailouts_enabled"] is True
    user.refresh_from_db()
    assert user.mailouts_enabled is True


def test_update_me_unknown_field_400(auth_client: Client) -> None:
    """Неизвестное поле даёт 400 (additionalProperties: false)."""
    response = auth_client.patch(
        "/api/v1/users/me/",
        data=json.dumps({"username": "hacked"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert "detail" in response.json()


def test_update_me_without_token_401(anon_client: Client) -> None:
    """Без токена: 401 (ErrorModel + WWW-Authenticate)."""
    response = anon_client.patch(
        "/api/v1/users/me/",
        data=json.dumps({"mailouts_enabled": False}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert "detail" in response.json()
    assert response.headers.get("WWW-Authenticate")
