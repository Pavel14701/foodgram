"""Оркестрация полного сида data/: порядок этапов и чтение recipes.json.

Только композиция модулей пакета: порядок фиксирован зависимостями
(рецепты ссылаются на теги, ингредиенты и авторов). Логика каждого
этапа - в своём модуле, консольный рендер - в management-команде.
"""

import json
from pathlib import Path
from typing import Any

from foodgram.seeding.constants import INGREDIENTS_CSV, RECIPES_JSON
from foodgram.seeding.ingredients import upsert_ingredients
from foodgram.seeding.recipes import seed_recipes
from foodgram.seeding.reporter import SeedReporter
from foodgram.seeding.tags import upsert_tags
from foodgram.seeding.uploads import SeedStorage
from foodgram.seeding.users import upsert_users


def seed_all(
    *,
    data_dir: Path,
    storage: SeedStorage,
    reporter: SeedReporter,
) -> int:
    """Полный сид data-dir: теги -> ингредиенты -> юзеры -> рецепты.

    Возвращает число созданных рецептов. Идемпотентен: существующее
    (тег по slug, ингредиент по имени, юзер по email, рецепт по имени)
    пропускается. Существование recipes.json проверяет команда - это
    валидация CLI-аргумента, до неё в БД ничего не пишется.
    """
    payload = _load_seed_data(data_dir / RECIPES_JSON)
    for name in upsert_tags():
        reporter.info(f"тег: {name}")
    upsert_ingredients(data_dir / INGREDIENTS_CSV, reporter)
    for email in upsert_users(payload):
        reporter.info(f"юзер: {email}")
    return seed_recipes(
        data_dir=data_dir,
        payload=payload,
        storage=storage,
        reporter=reporter,
    )


def _load_seed_data(path: Path) -> dict[str, Any]:
    """Читает recipes.json один раз на сид (users + recipes вместе)."""
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload
