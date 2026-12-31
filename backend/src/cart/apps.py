"""Конфиг приложения cart.

Сигналов нет: связки "пользователь - рецепт" не несут побочных
эффектов (кэш каталога они не трогают).
"""

from django.apps import AppConfig


class CartConfig(AppConfig):
    """AppConfig cart."""

    name = "cart"
    verbose_name = "Избранное и список покупок"
