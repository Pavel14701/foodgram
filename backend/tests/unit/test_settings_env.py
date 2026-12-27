"""Юнит-тесты env-хелперов настроек (_env_int/_env_str в settings.py)."""

import pytest

from foodgram.settings import _env_int, _env_str

pytestmark = pytest.mark.unit


def test_env_str_default_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """Без переменной - default."""
    monkeypatch.delenv("FG_TEST_VAR", raising=False)
    assert _env_str("FG_TEST_VAR", "fallback") == "fallback"


def test_env_str_value_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    """Заданная переменная сильнее default."""
    monkeypatch.setenv("FG_TEST_VAR", "custom")
    assert _env_str("FG_TEST_VAR", "fallback") == "custom"


def test_env_int_default_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """Без переменной - default (int)."""
    default = 42
    monkeypatch.delenv("FG_TEST_INT", raising=False)
    assert _env_int("FG_TEST_INT", default) == default


def test_env_int_parses_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Числовое значение парсится как int (str(value) - раунд-трип)."""
    value = 7
    monkeypatch.setenv("FG_TEST_INT", str(value))
    assert _env_int("FG_TEST_INT", 42) == value


def test_env_int_garbage_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    """Невалидное значение ломает парсинг - ошибка, а не дефолт."""
    monkeypatch.setenv("FG_TEST_INT", "not-a-number")
    with pytest.raises(ValueError):
        _env_int("FG_TEST_INT", 42)
