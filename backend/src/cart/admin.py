"""Админка корзины/избранного .

Favorite и ShoppingCart — «опасные» пользовательские связки: только
просмотр (ReadOnlyAdmin). Связки создаёт/удаляет CartService
(cart.logic) от имени пользователя, оператору нужны факты и поиск.
"""

from django.contrib import admin

from cart.models import Favorite, ShoppingCart
from foodgram.admin import ReadOnlyAdmin


@admin.register(Favorite)
class FavoriteAdmin(ReadOnlyAdmin):
    """Избранное: только просмотр."""

    list_display = ("user", "recipe")
    search_fields = ("user__email", "user__username")


@admin.register(ShoppingCart)
class ShoppingCartAdmin(ReadOnlyAdmin):
    """Список покупок: только просмотр."""

    list_display = ("user", "recipe")
    search_fields = ("user__email", "user__username")
