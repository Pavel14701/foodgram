"""Ограничение частоты запросов: фиксированное окно на кэше.

Без новых зависимостей: счётчик в django-кэше (django-redis). Деградация:
при недоступности Redis операции кэша возвращают None (IGNORE_EXCEPTIONS)
— лимитер разрешает запрос (fail-open): доступность сервиса важнее
строгости лимита, а сам сбой виден в логах (см. settings).

Окно «скользящее по попыткам»: каждая попытка переписывает счётчик и
обновляет TTL — атакующий не может дождаться сброса окна, продолжая
попытки. Для register/reset_password считаются все попытки (в т.ч.
успешные — анти-спам), для login — только неуспешные.
"""

from http import HTTPStatus

from django.core.cache import cache

from api.errors import DomainError


def window_count(scope: str, identifier: str, *, window_seconds: int) -> int:
    """Увеличивает счётчик попыток; новый счётчик открывает окно."""
    key = f"throttle:{scope}:{identifier}"
    count = (cache.get(key) or 0) + 1
    cache.set(key, count, timeout=window_seconds)
    return count


def window_count_peek(scope: str, identifier: str) -> int:
    """Текущий счётчик без увеличения (0 — попыток в окне нет)."""
    return cache.get(f"throttle:{scope}:{identifier}") or 0


def window_reset(scope: str, identifier: str) -> None:
    """Сбрасывает счётчик (например, после успешного входа)."""
    cache.delete(f"throttle:{scope}:{identifier}")


def enforce_window(
    scope: str,
    identifier: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    """Считает попытку; превышение лимита → 429 Too Many Requests."""
    if window_count(scope, identifier, window_seconds=window_seconds) > limit:
        raise DomainError(
            "too many requests, try again later",
            status=HTTPStatus.TOO_MANY_REQUESTS,
        )
