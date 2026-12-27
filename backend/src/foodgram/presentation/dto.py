"""Мапперы домена "пользователи и авторизация" в контрактные схемы.

Единственный источник сборки карточек пользователя (личная и
публичная - включая карточку автора внутри RecipeOut:
recipes.presentation.dto импортирует user_public отсюда, DTO не должен
расходиться между /users/, /users/me/ и подписками). Постраничная
сборка - api.pagination (общий строитель поверх django Paginator).
Recipe - чужая модель (recipes), читается только на чтение для ленты
автора; импорт моделей между приложениями - штатный Django, импорт
сервисов чужого приложения исключён.
"""

from api.generated.schemas import (
    RecipeShortOut,
    UserPrivateOut,
    UserPublicOut,
    UserWithRecipesPublicOut,
)
from foodgram.infra.storage import ObjectStoragePort, keys
from foodgram.models import User
from recipes.models import Recipe


def user_private(
    user: User,
    *,
    storage: ObjectStoragePort,
) -> UserPrivateOut:
    """Собственный профиль (/me, регистрация, аватар): с email.

    email_confirmed - было ли подтверждение по ссылке из письма;
    mailouts_enabled - согласие на МАССОВЫЕ рассылки (транзакционные
    письма - подтверждение/сброс - идут независимо от него).
    """
    return UserPrivateOut(
        id=user.pk,
        email=user.email,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        is_subscribed=False,
        email_confirmed=user.email_confirmed_at is not None,
        mailouts_enabled=user.mailouts_enabled,
        avatar=_avatar_url(storage, user),
    )


def user_public(
    user: User,
    *,
    is_subscribed: bool,
    storage: ObjectStoragePort,
) -> UserPublicOut:
    """Публичная карточка (список/профиль пользователей): без email."""
    return UserPublicOut(
        id=user.pk,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        is_subscribed=is_subscribed,
        avatar=_avatar_url(storage, user),
    )


def subscription_out(
    author: User,
    *,
    recipes_limit: int,
    storage: ObjectStoragePort,
) -> UserWithRecipesPublicOut:
    """Карточка автора с короткой лентой его рецептов.

    Recipe - чужая модель (recipes), читаем только на чтение для
    DTO; кросс-аппный импорт сервиса не нужен и запрещён.
    """
    recipes = Recipe.objects.filter(author=author).order_by(
        "-created_at",
        "-id",
    )
    recipes_count = recipes.count()
    short = [
        RecipeShortOut(
            id=recipe.pk,
            name=recipe.name,
            image=keys.public_url(storage, recipe.image_key),
            cooking_time=recipe.cooking_time,
        )
        for recipe in recipes[:recipes_limit]
    ]
    return UserWithRecipesPublicOut(
        id=author.pk,
        username=author.username,
        first_name=author.first_name,
        last_name=author.last_name,
        is_subscribed=True,
        avatar=_avatar_url(storage, author),
        recipes=short,
        recipes_count=recipes_count,
    )


def _avatar_url(storage: ObjectStoragePort, user: User) -> str | None:
    """URL аватара; аватара нет - None (пустая карточка)."""
    if not user.avatar_key:
        return None
    return keys.public_url(storage, user.avatar_key)
