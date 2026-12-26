"""Модели связок «пользователь ↔ рецепт».

Favorite и ShoppingCart на общей абстрактной базе UserRecipeLink.
Ссылки на чужие приложения — по строкам (``settings.AUTH_USER_MODEL`` и
``recipes.Recipe``), без импорта их моделей. Доменная логика связок
(добавление/удаление, PDF-выгрузка) — в ``cart.logic`` (CartService).
"""

from django.conf import settings
from django.db import models


class UserRecipeLink(models.Model):
    """Абстрактная связка «пользователь ↔ рецепт» с уникальностью."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    recipe = models.ForeignKey("recipes.Recipe", on_delete=models.CASCADE)

    class Meta:
        abstract = True
        constraints = [
            models.UniqueConstraint(
                fields=["user", "recipe"],
                name="%(app_label)s_%(class)s_uq",
            ),
        ]


class Favorite(UserRecipeLink):
    """Избранный рецепт пользователя."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorites",
    )
    recipe = models.ForeignKey(
        "recipes.Recipe",
        on_delete=models.CASCADE,
        related_name="favorited_by",
    )

    class Meta(UserRecipeLink.Meta):
        pass


class ShoppingCart(UserRecipeLink):
    """Рецепт в списке покупок пользователя."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cart",
    )
    recipe = models.ForeignKey(
        "recipes.Recipe",
        on_delete=models.CASCADE,
        related_name="in_carts",
    )

    class Meta(UserRecipeLink.Meta):
        pass
