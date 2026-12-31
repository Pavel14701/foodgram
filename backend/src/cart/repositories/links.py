"""Связки "пользователь - рецепт": создание и удаление.

Единые правила для Favorite и ShoppingCart: рецепт должен существовать
(404), повторное создание - AlreadyExists (400, по уникальному
ограничению БД), удаление отсутствующей связки - DomainError (400).
"""

from http import HTTPStatus

from django.db import IntegrityError, transaction

from api.errors import AlreadyExists, DomainError, NotFound
from cart.models import Favorite, ShoppingCart
from foodgram.models import User
from recipes.models import Recipe

#: Модель связки: у Favorite и ShoppingCart совпадает форма записи.
LinkModel = type[Favorite] | type[ShoppingCart]


def add_link(user: User, recipe_id: int, model: LinkModel) -> None:
    """Создаёт связку; рецепта нет -> 404, повторно -> 400."""
    if not Recipe.objects.filter(id=recipe_id).exists():
        raise NotFound("recipe not found")
    try:
        with transaction.atomic():
            model.objects.create(
                user=user,
                recipe_id=recipe_id,
            )
    except IntegrityError as err:
        raise AlreadyExists("already added") from err


def remove_link(user_id: int, recipe_id: int, model: LinkModel) -> None:
    """Удаляет связку; рецепта нет -> 404, связки нет -> 400."""
    if not Recipe.objects.filter(id=recipe_id).exists():
        raise NotFound("recipe not found")
    deleted, _ = model.objects.filter(
        user_id=user_id,
        recipe_id=recipe_id,
    ).delete()
    if deleted == 0:
        raise DomainError("nothing to remove", status=HTTPStatus.BAD_REQUEST)
