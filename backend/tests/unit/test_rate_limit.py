"""Юнит-тесты примитивов скользящего окна (api/rate_limit.py)."""

from http import HTTPStatus

import pytest
from django.core.cache import cache

from api.errors import DomainError
from api.rate_limit import (
    enforce_window,
    window_count,
    window_count_peek,
    window_reset,
)

pytestmark = pytest.mark.unit


def test_window_count_increments() -> None:
    """Каждая попытка увеличивает счётчик окна."""
    first = window_count("ut-scope", "id-1", window_seconds=60)
    second = window_count("ut-scope", "id-1", window_seconds=60)
    assert first == 1
    assert second == first + 1


def test_window_count_key_format() -> None:
    """Ключ - throttle:<scope>:<identifier>: формат завязан в test_throttle."""
    window_count("ut-scope", "id-2", window_seconds=60)
    assert cache.get("throttle:ut-scope:id-2") == 1


def test_window_count_scopes_are_independent() -> None:
    """Один identifier в разных scope - разные счётчики."""
    window_count("ut-scope-a", "id-3", window_seconds=60)
    assert window_count("ut-scope-b", "id-3", window_seconds=60) == 1


def test_window_count_peek_does_not_increment() -> None:
    """Peek читает счётчик, не считая попытку."""
    window_count("ut-scope", "id-4", window_seconds=60)
    first = window_count_peek("ut-scope", "id-4")
    second = window_count_peek("ut-scope", "id-4")
    assert first == 1
    assert second == first


def test_window_count_peek_missing_is_zero() -> None:
    """Попыток в окне нет - 0."""
    assert window_count_peek("ut-scope", "id-5") == 0


def test_window_reset_clears_counter() -> None:
    """Reset сбрасывает счётчик (успешный вход сбрасывает неуспешные)."""
    window_count("ut-scope", "id-6", window_seconds=60)
    window_reset("ut-scope", "id-6")
    assert window_count_peek("ut-scope", "id-6") == 0
    assert window_count("ut-scope", "id-6", window_seconds=60) == 1


def test_enforce_window_allows_up_to_limit() -> None:
    """Ровно limit попыток проходит (429 - только с limit+1)."""
    for _ in range(3):
        enforce_window("ut-scope", "id-7", limit=3, window_seconds=60)


def test_enforce_window_raises_429_over_limit() -> None:
    """Попытка за лимитом - DomainError со статусом 429."""
    for _ in range(2):
        enforce_window("ut-scope", "id-8", limit=2, window_seconds=60)
    with pytest.raises(DomainError) as exc_info:
        enforce_window("ut-scope", "id-8", limit=2, window_seconds=60)
    assert exc_info.value.status == HTTPStatus.TOO_MANY_REQUESTS
