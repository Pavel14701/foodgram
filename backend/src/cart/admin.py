"""Админка избранного и списка покупок.

Favorite и ShoppingCart - "опасные" пользовательские связки: только
просмотр (ReadOnlyAdmin). Связки создаёт/удаляет CartService
(cart.logic) от имени пользователя, оператору нужны факты и поиск.
"""

from django.contrib import admin

from cart.models import Favorite, ShoppingCart
from foodgram.admin import ReadOnlyAdmin


class UserRecipeLinkAdmin(ReadOnlyAdmin):
    """Общая списковая часть связок "пользователь - рецепт" (только чтение).

    Favorite и ShoppingCart показываются одинаково: кто и какой рецепт.
    """

    list_display = ("user", "recipe")
    search_fields = ("user__email", "user__username")


@admin.register(Favorite)
class FavoriteAdmin(UserRecipeLinkAdmin):
    """Избранное: только просмотр."""


@admin.register(ShoppingCart)
class ShoppingCartAdmin(UserRecipeLinkAdmin):
    """Список покупок: только просмотр."""
