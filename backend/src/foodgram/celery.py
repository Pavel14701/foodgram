"""Celery-приложение Foodgram.

Канон Django+Celery: экземпляр Celery в celery.py корневого пакета,
импорт в foodgram/__init__.py - ``celery -A foodgram`` и autodiscover
видят его из любого процесса (web, воркер, manage.py). Настройки
читаются из Django-settings с префиксом CELERY_ (CELERY_BROKER_URL и
т.д., см. settings.py). Задачи каждого приложения - в его tasks.py
(autodiscover_tasks): media/tasks.py - AVIF-конвертация.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "foodgram.settings")

app = Celery("foodgram")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
