"""Сборка RecipeOut для ответов эндпоинтов cart.

Кросс-апп импорт сервисов запрещён, модели и общие dto-хелперы
recipes импортируются штатно: единая сборка RecipeOut живёт в
recipes/dto.py, cart добавляет только точку входа с подставленным
storage (сигнатура ответов cart эндпоинтов совпадает с recipes).
"""

from api.generated.schemas import RecipeOut
from foodgram.infra.storage import ObjectStoragePort
from recipes.presentation import dto


def recipe_out(
    recipe_id: int,
    *,
    viewer_id: int | None,
    storage: ObjectStoragePort,
) -> RecipeOut:
    """RecipeOut эндпоинтов cart; рецепта нет -> NotFound (404)."""
    return dto.get_recipe_out(
        recipe_id,
        viewer_id=viewer_id,
        storage=storage,
    )
