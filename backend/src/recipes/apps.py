"""Конфиг приложения recipes (подключает сигналы)."""

from django.apps import AppConfig


class RecipesConfig(AppConfig):
    """AppConfig recipes."""

    name = "recipes"
    verbose_name = "Рецепты"

    def ready(self) -> None:
        """Импортирует модуль сигналов."""
        # Сигналы импортируют модели: до готовности реестра приложений
        # этот импорт невозможен, поэтому он живёт в ready()
        from recipes import signals  # noqa: F401, PLC0415
