"""Конфиг приложения foodgram.

Историческое приложение и домен "пользователи и авторизация"
(AUTH_USER_MODEL не переезжает - см. models.py). Держит свои миграции
(историю схемы) и management-команды, поэтому остаётся в INSTALLED_APPS.
Сигналы доменных аппов подключаются их собственными AppConfig
(например, recipes - пакет верхнего уровня на src/).
"""

from django.apps import AppConfig


class FoodgramConfig(AppConfig):
    """AppConfig foodgram."""

    name = "foodgram"
    verbose_name = "Пользователи и авторизация"
