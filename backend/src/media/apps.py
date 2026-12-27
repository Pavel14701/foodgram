"""Конфигурация приложения media."""

from django.apps import AppConfig


class MediaConfig(AppConfig):
    """Моделей нет: обработка живёт в services/tasks (Celery-воркер)."""

    name = "media"
    verbose_name = "AVIF-конвертация"
