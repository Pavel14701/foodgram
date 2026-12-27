"""Тесты "тонкости" команд сидирования (CLI-обвязка foodgram.seeding).

Валидация входа остаётся в команде и обязана срабатывать ДО любых
записей в БД: нет recipes.json - CommandError, каталог не тронут.
"""

from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from recipes.models import Tag

pytestmark = pytest.mark.seed


def test_seed_recipes_aborts_without_recipes_json(tmp_path: Path) -> None:
    """Нет recipes.json - CommandError и БД не тронута.

    Проверка входа живёт в команде (это валидация CLI-аргумента) и
    выполняется до сида: раньше таким же образом падал handle.
    """
    with pytest.raises(CommandError, match="Не найден файл"):
        call_command("seed_recipes", f"--data-dir={tmp_path}")
    assert Tag.objects.count() == 0
