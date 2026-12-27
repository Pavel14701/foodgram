"""Примитивы rate-limit: скользящее окно попыток на django-кэше.

Механика лимитера, общая для двух потребителей: per-email/per-action
лимитер доменной логики (foodgram/logic.py - login/register/reset) и
per-IP middleware (api/ip_throttle.py). Формат ключа ``throttle:<scope>:
<identifier>`` - часть поведения: на него завязаны тесты (test_throttle).

Деградация: при недоступности Redis операции кэша возвращают None
(IGNORE_EXCEPTIONS в settings) - лимитер разрешает запрос (fail-open):
доступность сервиса важнее строгости лимита, а сам сбой виден в логах.

Окно "скользящее по попыткам": каждая попытка переписывает счётчик и
обновляет TTL - атакующий не может дождаться сброса окна, продолжая
попытки. Для register/reset считаются все попытки (в т.ч. успешные -
анти-спам), для login - только неуспешные.
"""

from http import HTTPStatus

from django.core.cache import cache

from api.errors import DomainError


def _cache_key(scope: str, identifier: str) -> str:
    """Ключ счётчика: scope изолирует лимиты, identifier - кого считать."""
    return f"throttle:{scope}:{identifier}"


def window_count(scope: str, identifier: str, *, window_seconds: int) -> int:
    """Увеличивает счётчик попыток; новый счётчик открывает окно."""
    key = _cache_key(scope, identifier)
    count = (cache.get(key) or 0) + 1
    cache.set(key, count, timeout=window_seconds)
    return count


def window_count_peek(scope: str, identifier: str) -> int:
    """Текущий счётчик без увеличения (0 - попыток в окне нет)."""
    return cache.get(_cache_key(scope, identifier)) or 0


def window_reset(scope: str, identifier: str) -> None:
    """Сбрасывает счётчик (например, после успешного входа)."""
    cache.delete(_cache_key(scope, identifier))


def enforce_window(
    scope: str,
    identifier: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    """Считает попытку; превышение лимита -> 429 Too Many Requests."""
    if window_count(scope, identifier, window_seconds=window_seconds) > limit:
        raise DomainError(
            "too many requests, try again later",
            status=HTTPStatus.TOO_MANY_REQUESTS,
        )
