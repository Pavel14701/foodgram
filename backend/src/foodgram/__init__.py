"""Foodgram backend (Django + DRF + Garage).

Импорт celery_app на уровне пакета - канон Django+Celery: без него
``celery -A foodgram`` не находит приложение (см. foodgram/celery.py).
"""

from foodgram.celery import app as celery_app

__all__ = ("celery_app",)
