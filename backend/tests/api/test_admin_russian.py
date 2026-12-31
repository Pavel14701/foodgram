"""Русская админка: регистрация моделей, русские подписи, поиск и фильтры.

Требование ревьюера: админка целиком на русском; зарегистрированы
теги, ингредиенты, рецепты (состав - инлайн), объекты избранного,
списка покупок и подписки; у пользователей поиск по имени и email,
у ингредиентов - по названию; у рецептов фильтр по тегам и колонка
с числом добавлений в избранное. Проверяется рендер индекса и
страниц модели под суперпользователем.
"""

from http import HTTPStatus

import pytest
from django.contrib import admin
from django.test import Client

from cart.admin import ShoppingCartAdmin
from cart.models import Favorite, ShoppingCart
from foodgram.admin import SubscriptionAdmin, UserAdmin
from foodgram.models import Subscription, User
from recipes.admin import (
    IngredientAdmin,
    RecipeAdmin,
    RecipeIngredientInline,
    TagAdmin,
)
from recipes.models import Ingredient, Recipe, Tag

pytestmark = pytest.mark.api

#: Модели, обязательные к регистрации в админ-зоне
REQUIRED_MODELS = (
    Tag,
    Recipe,
    Favorite,
    ShoppingCart,
    Subscription,
    User,
)


@pytest.fixture
def superuser(db: None) -> User:  # noqa: ARG001
    """Суперпользователь (полный доступ к админке)."""
    return User.objects.create_superuser(
        email="root@example.com",
        password="secret-pass-1",
        username="root",
        first_name="Супер",
        last_name="Админ",
    )


@pytest.fixture
def superuser_client(client: Client, superuser: User) -> Client:
    """Клиент под суперпользователем."""
    client.force_login(superuser)
    return client


def test_required_models_registered() -> None:
    """Все обязательные модели зарегистрированы в admin.site."""
    for model in REQUIRED_MODELS:
        assert model in admin.site._registry, model.__name__


def test_recipe_ingredients_are_inline() -> None:
    """Состав рецепта доступен как инлайн на странице рецепта."""
    recipe_admin = admin.site._registry[Recipe]
    assert RecipeIngredientInline in recipe_admin.inlines


def test_admin_index_is_russian(superuser_client: Client) -> None:
    """Шапка и разделы индекса - на русском."""
    response = superuser_client.get("/admin/")
    assert response.status_code == HTTPStatus.OK
    content = response.content.decode("utf-8")
    assert "Админ-панель Foodgram" in content
    assert "Управление данными Foodgram" in content
    assert "Рецепты" in content
    assert "Избранное и список покупок" in content
    assert "Пользователи и авторизация" in content
    assert "Исходящая почта" in content


def test_recipe_change_page_russian_labels(
    superuser_client: Client,
    recipe: Recipe,
) -> None:
    """Подписи полей на странице рецепта - на русском."""
    response = superuser_client.get(
        f"/admin/recipes/recipe/{recipe.pk}/change/",
    )
    assert response.status_code == HTTPStatus.OK
    content = response.content.decode("utf-8")
    for label in (
        "Автор:",
        "Название:",
        "Теги:",
        "Время приготовления:",
    ):
        assert label in content, label
    # Заголовки инлайнов рендерятся без двоеточия
    assert "Ингредиенты в рецептах" in content
    assert "Блоки контента рецептов" in content


def test_recipe_changelist_has_favorites_column(
    superuser_client: Client,
    recipe: Recipe,
) -> None:
    """Колонка "В избранном" с числом добавлений в списке рецептов."""
    Favorite.objects.create(user=recipe.author, recipe=recipe)
    response = superuser_client.get("/admin/recipes/recipe/")
    assert response.status_code == HTTPStatus.OK
    content = response.content.decode("utf-8")
    assert "В избранном" in content
    # Аннотация посчитала: единица в строке рецепта
    assert '<td class="field-favorites_count">1</td>' in content


def test_search_filters_of_registered_admins() -> None:
    """Поиск и фильтры зарегистрированных админок (требования ревьюера)."""
    user_admin = admin.site._registry[User]
    assert isinstance(user_admin, UserAdmin)
    assert "email" in user_admin.search_fields
    assert "username" in user_admin.search_fields

    recipe_admin = admin.site._registry[Recipe]
    assert isinstance(recipe_admin, RecipeAdmin)
    assert "name" in recipe_admin.search_fields
    assert "author__username" in recipe_admin.search_fields
    assert "tags" in recipe_admin.list_filter

    tag_admin = admin.site._registry[Tag]
    assert isinstance(tag_admin, TagAdmin)
    assert "name" in tag_admin.search_fields

    cart_admin = admin.site._registry[ShoppingCart]
    assert isinstance(cart_admin, ShoppingCartAdmin)
    assert "user__email" in cart_admin.search_fields

    subscription_admin = admin.site._registry[Subscription]
    assert isinstance(subscription_admin, SubscriptionAdmin)


def test_ingredient_admin_search() -> None:
    """Поиск ингредиентов по названию (registered IngredientAdmin)."""
    ingredient_admin = admin.site._registry[Ingredient]
    assert isinstance(ingredient_admin, IngredientAdmin)
    assert "name" in ingredient_admin.search_fields


def test_recipe_with_readonly_links_can_be_deleted(
    superuser_client: Client,
    recipe: Recipe,
    another_user: User,
) -> None:
    """Рецепт из чужого избранного и покупок удаляется из админки.

    Связки идут каскадом: страница удаления не отказывает в правах.
    """
    Favorite.objects.create(user=another_user, recipe=recipe)
    ShoppingCart.objects.create(user=another_user, recipe=recipe)
    url = f"/admin/recipes/recipe/{recipe.pk}/delete/"
    page = superuser_client.get(url)
    assert page.status_code == HTTPStatus.OK
    assert "Не удается удалить" not in page.content.decode("utf-8")
    response = superuser_client.post(url, {"post": "yes"})
    assert response.status_code == HTTPStatus.FOUND
    assert not Recipe.objects.filter(pk=recipe.pk).exists()
    assert not Favorite.objects.exists()
    assert not ShoppingCart.objects.exists()


def test_user_with_subscription_can_be_deleted(
    superuser_client: Client,
    user: User,
    another_user: User,
) -> None:
    """Автор с подписчиком удаляется из админки, подписка - каскадом."""
    Subscription.objects.create(user=user, author=another_user)
    url = f"/admin/foodgram/user/{another_user.pk}/delete/"
    page = superuser_client.get(url)
    assert page.status_code == HTTPStatus.OK
    assert "Не удается удалить" not in page.content.decode("utf-8")
    response = superuser_client.post(url, {"post": "yes"})
    assert response.status_code == HTTPStatus.FOUND
    assert not User.objects.filter(pk=another_user.pk).exists()
    assert not Subscription.objects.exists()


def test_readonly_link_delete_stays_forbidden(
    superuser_client: Client,
    recipe: Recipe,
    another_user: User,
) -> None:
    """Саму связку избранного удалить нельзя даже суперпользователю."""
    favorite = Favorite.objects.create(user=another_user, recipe=recipe)
    response = superuser_client.post(
        f"/admin/cart/favorite/{favorite.pk}/delete/", {"post": "yes"}
    )
    assert response.status_code == HTTPStatus.FORBIDDEN
