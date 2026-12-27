"""Тесты админки : доступ staff-only, read-only, presign.

Админка - операторский UI поверх доменных приложений: staff видит
списки, "опасные" связки (Subscription/Favorite/ShoppingCart) не
мутируются, bootstrap_admin идемпотентен. Клиент - Django test Client
с force_login.
"""

from http import HTTPStatus
from io import StringIO

import pytest
from django.contrib import admin
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client

from cart.models import Favorite, ShoppingCart
from foodgram.models import Subscription, User
from recipes.admin import RecipeAdmin
from recipes.models import Recipe
from recipes.repositories.cache import TAGS_CACHE_KEY
from tests.support.factories import RecipeFactory

pytestmark = pytest.mark.api


@pytest.fixture
def staff_user(db: None) -> User:  # noqa: ARG001
    """Staff-оператор (не суперпользователь)."""
    return User.objects.create_user(
        email="operator@example.com",
        password="secret-pass-1",
        username="operator",
        first_name="Опер",
        last_name="Админ",
        is_staff=True,
    )


@pytest.fixture
def staff_client(client: Client, staff_user: User) -> Client:
    """Клиент под staff-оператором."""
    client.force_login(staff_user)
    return client


@pytest.fixture
def subscription(user: User, another_user: User) -> Subscription:
    """Подписка первого пользователя на второго."""
    return Subscription.objects.create(user=user, author=another_user)


@pytest.fixture
def favorite(user: User, recipe: Recipe) -> Favorite:
    """Избранное: рецепт основного пользователя."""
    return Favorite.objects.create(user=user, recipe=recipe)


@pytest.fixture
def cart_item(user: User, recipe: Recipe) -> ShoppingCart:
    """Список покупок: рецепт основного пользователя."""
    return ShoppingCart.objects.create(user=user, recipe=recipe)


def test_admin_closes_anonymous_and_non_staff(
    client: Client,
    user: User,
) -> None:
    """Аноним и не-staff не попадают в админку - редирект на её логин."""
    anonymous = client.get("/admin/recipes/recipe/")
    assert anonymous.status_code == HTTPStatus.FOUND
    assert anonymous["Location"].startswith("/admin/login/")

    client.force_login(user)  # обычный пользователь без is_staff
    non_staff = client.get("/admin/foodgram/subscription/")
    assert non_staff.status_code == HTTPStatus.FOUND
    assert non_staff["Location"].startswith("/admin/login/")


def test_staff_sees_model_lists(staff_client: Client, recipe: Recipe) -> None:
    """Staff видит страницы индекса и всех зарегистрированных моделей."""
    assert staff_client.get("/admin/").status_code == HTTPStatus.OK
    changelists = (
        "/admin/foodgram/user/",
        "/admin/foodgram/subscription/",
        "/admin/recipes/tag/",
        "/admin/recipes/ingredient/",
        "/admin/recipes/recipe/",
        "/admin/cart/favorite/",
        "/admin/cart/shoppingcart/",
    )
    for page in changelists:
        assert staff_client.get(page).status_code == HTTPStatus.OK

    listing = staff_client.get("/admin/recipes/recipe/")
    assert recipe.name in listing.content.decode("utf-8")


def test_readonly_admin_rejects_mutations(
    staff_client: Client,
    subscription: Subscription,
    favorite: Favorite,
    cart_item: ShoppingCart,
) -> None:
    """POST на add/change "опасных" моделей отклоняется (403)."""
    for add_url in (
        "/admin/foodgram/subscription/add/",
        "/admin/cart/favorite/add/",
        "/admin/cart/shoppingcart/add/",
    ):
        response = staff_client.post(add_url, data={})
        assert response.status_code == HTTPStatus.FORBIDDEN

    for obj in (subscription, favorite, cart_item):
        opts = obj._meta
        prefix = f"/admin/{opts.app_label}/{opts.model_name}"
        response = staff_client.post(f"{prefix}/{obj.pk}/change/", data={})
        assert response.status_code == HTTPStatus.FORBIDDEN


def test_recipe_presigned_image_url(
    staff_client: Client,
    recipe: Recipe,
) -> None:
    """На странице рецепта - presigned GET из storage-порта."""
    page = staff_client.get(f"/admin/recipes/recipe/{recipe.pk}/change/")
    assert page.status_code == HTTPStatus.OK
    # InMemoryStorage (тестовый DI) подписывает как "memory://{key}":
    # админка получает short-lived presigned GET на каждый запрос.
    body = page.content.decode("utf-8")
    assert f"memory://{recipe.image_key}" in body

    empty = RecipeFactory(author=recipe.author)
    Recipe.objects.filter(pk=empty.pk).update(image_key="")
    empty.refresh_from_db()
    recipe_admin = RecipeAdmin(Recipe, admin.site)
    assert recipe_admin.presigned_image_url(empty) == "—"
    dash_page = staff_client.get(
        f"/admin/recipes/recipe/{empty.pk}/change/",
    )
    assert dash_page.status_code == HTTPStatus.OK


def test_tag_admin_add_invalidates_cache(staff_client: Client) -> None:
    """Правка тега из админки сбрасывает кэш каталога (сигналы recipes)."""
    cache.set(TAGS_CACHE_KEY, b"cached", timeout=60)
    response = staff_client.post(
        "/admin/recipes/tag/add/",
        data={"name": "Полдник", "slug": "brunch"},
    )
    assert response.status_code == HTTPStatus.FOUND
    assert cache.get(TAGS_CACHE_KEY) is None


def test_bootstrap_admin_creates_and_updates_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """bootstrap_admin создаёт учётку один раз, повтором меняет пароль."""
    monkeypatch.setenv("DJANGO_SUPERUSER_EMAIL", "root@example.com")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "first-pass")
    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "root")

    out = StringIO()
    call_command("bootstrap_admin", stdout=out)
    created = User.objects.get(email="root@example.com")
    assert created.is_superuser
    assert created.is_staff
    assert created.check_password("first-pass")

    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "second-pass")
    out_second = StringIO()
    call_command("bootstrap_admin", stdout=out_second)
    assert User.objects.filter(email="root@example.com").count() == 1
    created.refresh_from_db()
    assert created.check_password("second-pass")
    assert "обновлён" in out_second.getvalue()


def test_bootstrap_admin_noop_without_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Без DJANGO_SUPERUSER_* команда - no-op с ясным сообщением."""
    for env_var in (
        "DJANGO_SUPERUSER_EMAIL",
        "DJANGO_SUPERUSER_PASSWORD",
        "DJANGO_SUPERUSER_USERNAME",
    ):
        monkeypatch.delenv(env_var, raising=False)

    out = StringIO()
    call_command("bootstrap_admin", stdout=out)
    assert User.objects.count() == 0
    assert "пропущен" in out.getvalue()
