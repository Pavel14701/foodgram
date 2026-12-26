"""Общие фикстуры тестов Foodgram."""

from collections.abc import Generator
from typing import Any

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client

from foodgram.infra.storage import InMemoryStorage
from foodgram.models import (
    AuthToken,
    User,
)
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeIngredient,
    Tag,
)
from tests.di import override_storage, reset_container

DEFAULT_COOKING_TIME = 20
DEFAULT_INGREDIENT_AMOUNT = 200


@pytest.fixture(autouse=True)
def _clear_cache(settings: Any) -> None:  # noqa: ANN401
    """Locmem-кэш в тестах (Redis может не быть) + очистка между тестами."""
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        },
    }
    cache.clear()


@pytest.fixture(autouse=True)
def _db_access(db: None) -> Generator[None]:  # noqa: ARG001
    """Все тесты могут трогать БД (сервисы ходят в неё из коробки)."""
    yield


@pytest.fixture(autouse=True)
def _fast_passwords(settings: Any) -> None:  # noqa: ANN401
    """MD5 в тестах: Argon2 даёт ~300 мс на хэш."""
    settings.PASSWORD_HASHERS = [
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ]


@pytest.fixture
def storage() -> InMemoryStorage:
    """InMemoryStorage на тест."""
    return InMemoryStorage()


@pytest.fixture(autouse=True)
def _di_storage(storage: InMemoryStorage) -> Generator[None]:
    """Подменяет storage-порт на тестовый (контейнер остаётся на тест)."""
    override_storage(storage)
    yield
    reset_container()


@pytest.fixture
def user(db: None) -> User:  # noqa: ARG001
    """Основной тестовый пользователь."""
    return User.objects.create_user(
        email="u@example.com",
        password="secret-pass-1",
        username="u",
        first_name="Усе",
        last_name="Тестов",
    )


@pytest.fixture
def another_user(db: None) -> User:  # noqa: ARG001
    """Второй пользователь для чужих рецептов."""
    return User.objects.create_user(
        email="a@example.com",
        password="secret-pass-1",
        username="a",
        first_name="Анон",
        last_name="Тестов",
    )


@pytest.fixture
def third_user(db: None) -> User:  # noqa: ARG001
    """Третий пользователь для проверок прав доступа."""
    return User.objects.create_user(
        email="outsider_sig@example.com",
        password="secret-pass-1",
        username="outsider_sig",
        first_name="Третий",
        last_name="Участник",
    )


@pytest.fixture
def token_for(user: User) -> str:
    """Токен основного пользователя."""
    _, raw = AuthToken.issue(user=user, name="test")
    return raw


@pytest.fixture
def another_token_for(another_user: User) -> str:
    """Токен второго пользователя."""
    _, raw = AuthToken.issue(user=another_user, name="test")
    return raw


@pytest.fixture
def client() -> Client:
    """Местозаполнитель (клиент создаётся в auth_client)."""
    return Client()


@pytest.fixture
def auth_client(client: Client, token_for: str) -> Client:
    """Клиент с Authorization: Token."""
    client.defaults["HTTP_AUTHORIZATION"] = f"Token {token_for}"
    return client


@pytest.fixture
def another_auth_client(another_token_for: str) -> Client:
    """Отдельный клиент с токеном второго пользователя."""
    second_client = Client()
    second_client.defaults["HTTP_AUTHORIZATION"] = f"Token {another_token_for}"
    return second_client


@pytest.fixture
def anon_client() -> Client:
    """Анонимный клиент."""
    return Client()


@pytest.fixture
def tag(db: None) -> Tag:  # noqa: ARG001
    """Тег «Завтрак»."""
    return Tag.objects.create(name="Завтрак", slug="breakfast")


@pytest.fixture
def ingredient(db: None) -> Ingredient:  # noqa: ARG001
    """Ингредиент «Мука»."""
    return Ingredient.objects.create(name="Мука", measurement_unit="г")


@pytest.fixture
def recipe(user: User, tag: Tag, ingredient: Ingredient) -> Recipe:
    """Рецепт основного пользователя с тегом, ингредиентом и text-блоком."""
    image_key = f"recipes/{user.pk}/00000000-0000-0000-0000-000000000001.png"
    recipe_obj = Recipe.objects.create(
        author=user,
        name="Блины",
        image_key=image_key,
        text="Смешать и жарить",
        cooking_time=DEFAULT_COOKING_TIME,
    )
    RecipeBlock.objects.create(
        recipe=recipe_obj,
        kind=RecipeBlock.KIND_TEXT,
        text=recipe_obj.text,
        order=0,
    )
    recipe_obj.tags.add(tag)
    RecipeIngredient.objects.create(
        recipe=recipe_obj,
        ingredient=ingredient,
        amount=DEFAULT_INGREDIENT_AMOUNT,
    )
    return recipe_obj


@pytest.fixture
def seed_demo(db: None) -> None:  # noqa: ARG001
    """Демо-теги/ингредиенты через management-команду."""
    call_command("seed_demo")
