"""Конфиг приложения api.

Транспорт-слой контракта: сгенерированные сериализаторы/ViewSet'ы/urls
и ручное glue (errors/token_auth/pagination/renderers/request). Моделей
нет - приложения api не касается схема БД, миграций у него не
появляется; в админке не регистрируется.
"""

from django.apps import AppConfig


class ApiConfig(AppConfig):
    """AppConfig api: русское имя для раздела админки."""

    name = "api"
    verbose_name = "Транспорт контракта (API)"
