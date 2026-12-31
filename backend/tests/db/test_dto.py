"""Юнит-тесты DTO-мапперов foodgram и пагинации (api.pagination).

Модуль: foodgram.presentation.dto.
Мапперы - единственный источник карточек пользователя для /users/,
/users/me/ и подписок: проверяем состав полей (email только в личной
карточке), URL аватаров из storage-порта и лимит ленты автора.
"""

import pytest

from api import pagination
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from foodgram.presentation import dto
from recipes.models import Recipe
from tests.support.factories import RecipeFactory

pytestmark = pytest.mark.db

AUTHOR_RECIPES_COUNT = 3
#: Лимит ленты автора в тесте subscription_out (меньше AUTHOR_RECIPES_COUNT)
FEED_RECIPES_LIMIT = 2
USERS_TOTAL = 2
LAST_PAGE = 2


def test_user_private_maps_email_and_avatar(
    storage: InMemoryStorage,
    user: User,
) -> None:
    """Личная карточка: email, is_subscribed=False, URL аватара."""
    avatar_key = f"avatars/{user.pk}/card.png"
    user.avatar_key = avatar_key

    out = dto.user_private(user, storage=storage)

    assert out.id == user.pk
    assert out.email == user.email
    assert out.is_subscribed is False
    assert out.avatar == f"memory://{avatar_key}"


def test_user_private_without_avatar_is_none(
    storage: InMemoryStorage,
    user: User,
) -> None:
    """Аватара нет -> avatar=None, карточка собирается без ошибки."""
    user.avatar_key = None

    out = dto.user_private(user, storage=storage)

    assert out.avatar is None


def test_user_public_hides_email(
    storage: InMemoryStorage,
    user: User,
) -> None:
    """Публичная карточка: без email; is_subscribed берётся из аргумента."""
    out = dto.user_public(user, is_subscribed=True, storage=storage)

    assert not hasattr(out, "email")
    assert out.is_subscribed is True
    assert out.avatar is None


def test_subscription_out_limits_recipes_full_count(
    storage: InMemoryStorage,
    another_user: User,
) -> None:
    """Карточка автора: полное recipes_count, лента - свежие по лимиту."""
    RecipeFactory(author=another_user)
    RecipeFactory(author=another_user)
    newest = RecipeFactory(author=another_user)

    out = dto.subscription_out(
        another_user,
        recipes_limit=FEED_RECIPES_LIMIT,
        storage=storage,
    )

    assert out.is_subscribed is True
    assert out.recipes_count == AUTHOR_RECIPES_COUNT
    ids = [recipe.id for recipe in out.recipes]
    # Порядок ленты: -created_at, -id -> два самых свежих, новый первый
    author_recipe_ids = Recipe.objects.filter(
        author=another_user,
    ).values_list("pk", flat=True)
    assert ids == sorted(author_recipe_ids, reverse=True)[:2]
    assert ids[0] == newest.pk
    top_recipe = Recipe.objects.get(pk=newest.pk)
    assert out.recipes[0].image == f"memory://{top_recipe.image_key}"


def test_paginate_maps_contract_page(user: User) -> None:
    """Пагинация: счётчики контракта Paginated + маппинг элементов."""
    second = User.objects.create_user(
        email="paginate@example.com",
        password="secret-pass-1",
        username="paginate-user",
        first_name="Второй",
        last_name="Пользователь",
    )
    queryset = User.objects.filter(id__in=(user.pk, second.pk)).order_by("id")

    out = pagination.build_page(
        queryset,
        limit=1,
        page=2,
        map_item=lambda item: item.pk,
    )

    assert out.count == USERS_TOTAL
    assert out.num_pages == USERS_TOTAL
    assert out.per_page == 1
    assert out.page.number == LAST_PAGE
    assert out.page.object_list == [second.pk]
