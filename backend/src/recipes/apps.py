"""Конфиг приложения recipes (подключает сигналы)."""

from django.apps import AppConfig


class RecipesConfig(AppConfig):
    """AppConfig recipes."""

    name = "recipes"

    def ready(self) -> None:
        """Импортирует модуль сигналов."""
        from recipes import signals  # noqa: F401, PLC0415
