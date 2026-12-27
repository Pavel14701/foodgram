"""Redis-блокировка конвертации одного ключа (защита от дубликатов).

Задача convert_to_avif может ставиться дважды (пользователь сохранил
рецепт повторно, команда enqueue_media_conversions запущена параллельно
с триггером): конвертировать один ключ должны ровно два раза - ноль и
один. Redis-блокировка ``media:avif:{key}`` (django-redis cache.lock,
TTL 600) берётся перед работой и отпускается в finally; не взялась -
кто-то уже конвертирует, задача выходит.

django-redis не единственный бэкенд кэша в проекте: в тестах кэш -
locmem, распределённых локов не знающий. Для него фолбэк - атомарный
``cache.add`` (семафор "первый занял") с release через ``cache.delete``:
семантика та же, инфраструктура проще.
"""

from typing import Any

import structlog
from django.core.cache import cache

from media.domain.avif import lock_key

logger = structlog.get_logger(__name__)

#: TTL блокировки (сек): больше soft-time-limit задачи (240), чтобы
#: живая конвертация не потеряла блокировку; меньше часа, чтобы
#: упавший воркер не блокировал ключ навсегда.
LOCK_TIMEOUT_SECONDS = 600


class ConversionLock:
    """Взятая блокировка: вызывающий обязан release() в finally."""

    __slots__ = ("_name", "_redis_lock")

    def __init__(self, *, name: str, redis_lock: Any) -> None:
        self._name = name
        self._redis_lock = redis_lock

    def release(self) -> None:
        """Отпускает блокировку; сбой логируется, не бросается."""
        try:
            if self._redis_lock is not None:
                self._redis_lock.release()
            else:
                cache.delete(self._name)
        except Exception:  # noqa: BLE001
            logger.debug("avif_lock_release_failed", lock=self._name)


def acquire(key: str) -> ConversionLock | None:
    """Пытается взять блокировку ключа; None - уже конвертируется."""
    name = lock_key(key)
    if hasattr(cache, "lock"):
        # django-redis (prod): распределённый лок Redis; release()
        # обязан зваться у ТОГО ЖЕ объекта (токен держится в инстансе).
        redis_lock = cache.lock(name, timeout=LOCK_TIMEOUT_SECONDS)
        if not redis_lock.acquire(blocking=False):
            return None
        return ConversionLock(name=name, redis_lock=redis_lock)
    # Локальный кэш без локов (locmem в тестах): атомарный "add если нет".
    if cache.add(name, "1", timeout=LOCK_TIMEOUT_SECONDS):
        return ConversionLock(name=name, redis_lock=None)
    return None
