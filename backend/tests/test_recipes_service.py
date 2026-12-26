"""Модульные тесты сервисного слоя RecipesService и PDF-рендерера."""

import re
from pathlib import Path
from typing import Final

import pytest
from django.test import TestCase

from api.errors import DomainError, ImageKeyNotFound
from api.generated.actor import AuthActor
from api.generated.contracts import (
    DeleteRecipeCommand,
    UpdateRecipeCommand,
)
from foodgram.infra.di import resolve
from foodgram.infra.pdf import FpdfShoppingListRenderer
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from recipes.logic import RecipesService
from recipes.models import Recipe

MAX_NAME_LEN: Final[int] = 100
INVALID_COOKING_TIME: Final[int] = 0
SAMPLE_AMOUNT: Final[int] = 250
BAD_REQUEST_STATUS: Final[int] = 400
MULTIPAGE_ITEM_COUNT: Final[int] = 105
MIN_MULTIPAGE_PAGES: Final[int] = 2
MIN_PDF_SIZE: Final[int] = 1024


def _pdf_page_count(pdf_bytes: bytes) -> int:
    """Число страниц PDF: объекты /Type /Page (кроме /Type /Pages)."""
    return len(re.findall(rb"/Type\s*/Page(?!s)", pdf_bytes))


def _actor_for(user: User) -> AuthActor:
    return AuthActor(
        user_id=user.pk,
        token_key="test-token",
        viewer_id=user.pk,
    )


@pytest.fixture
def recipes_service() -> RecipesService:
    """Резолвит RecipesService из тестового DI-контейнера."""
    return resolve(RecipesService)


@pytest.mark.parametrize(
    "command",
    [
        UpdateRecipeCommand(recipe_id=1, name=""),
        UpdateRecipeCommand(recipe_id=1, name="x" * (MAX_NAME_LEN + 1)),
        UpdateRecipeCommand(recipe_id=1, text=""),
        UpdateRecipeCommand(recipe_id=1, cooking_time=INVALID_COOKING_TIME),
        UpdateRecipeCommand(recipe_id=1, tags=[]),
        UpdateRecipeCommand(recipe_id=1, ingredients=[]),
        UpdateRecipeCommand(recipe_id=1, image_key="recipes/1/not-a-uuid.png"),
    ],
)
def test_update_recipe_rejects_invalid_patch_fields(
    recipes_service: RecipesService,
    user: User,
    recipe: Recipe,
    command: UpdateRecipeCommand,
) -> None:
    """Невалидные поля в PATCH отклоняются с 400 до открытия транзакции."""
    patched = UpdateRecipeCommand(
        recipe_id=recipe.pk,
        name=command.name,
        image_key=command.image_key,
        tags=command.tags,
        cooking_time=command.cooking_time,
        text=command.text,
        ingredients=command.ingredients,
    )

    with pytest.raises(DomainError) as exc_info:
        recipes_service.update_recipe(actor=_actor_for(user), command=patched)

    assert exc_info.value.status == BAD_REQUEST_STATUS


def test_update_recipe_missing_new_image_key_raises(
    recipes_service: RecipesService,
    user: User,
    recipe: Recipe,
) -> None:
    """Если нового image_key нет в storage → ImageKeyNotFound."""
    missing_key = f"recipes/{user.pk}/11111111-1111-1111-1111-111111111111.png"

    with pytest.raises(ImageKeyNotFound):
        recipes_service.update_recipe(
            actor=_actor_for(user),
            command=UpdateRecipeCommand(
                recipe_id=recipe.pk,
                image_key=missing_key,
            ),
        )


def test_update_recipe_deletes_old_image_on_commit(
    recipes_service: RecipesService,
    storage: InMemoryStorage,
    user: User,
    recipe: Recipe,
) -> None:
    """При замене картинки старый image_key удаляется после коммита."""
    old_key = recipe.image_key
    storage.put(key=old_key, content=b"old", content_type="image/png")
    new_key = f"recipes/{user.pk}/22222222-2222-2222-2222-222222222222.png"
    storage.put(key=new_key, content=b"new", content_type="image/png")

    with TestCase.captureOnCommitCallbacks(execute=True):
        recipes_service.update_recipe(
            actor=_actor_for(user),
            command=UpdateRecipeCommand(
                recipe_id=recipe.pk,
                image_key=new_key,
            ),
        )

    assert storage.head_object(key=old_key) is None
    assert storage.head_object(key=new_key) is not None


def test_delete_recipe_removes_image_on_commit(
    recipes_service: RecipesService,
    storage: InMemoryStorage,
    user: User,
    recipe: Recipe,
) -> None:
    """Удаление рецепта чистит его объект в storage после коммита."""
    key = recipe.image_key
    storage.put(key=key, content=b"img", content_type="image/png")

    with TestCase.captureOnCommitCallbacks(execute=True):
        recipes_service.delete_recipe(
            actor=_actor_for(user),
            command=DeleteRecipeCommand(recipe_id=recipe.pk),
        )

    assert storage.head_object(key=key) is None


def test_fpdf_renderer_cyrillic_and_missing_font(tmp_path: Path) -> None:
    """Рендерер собирает PDF с кириллицей и падает без файла шрифта."""
    renderer = FpdfShoppingListRenderer()
    pdf_bytes = renderer.render([("Мука пшеничная", "г", SAMPLE_AMOUNT)])
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes
    assert len(pdf_bytes) > MIN_PDF_SIZE

    with pytest.raises(FileNotFoundError):
        FpdfShoppingListRenderer(font_path=tmp_path / "missing.otf")


def test_fpdf_renderer_empty_list_is_valid_pdf() -> None:
    """Пустой список покупок тоже даёт валидный одностраничный PDF."""
    pdf_bytes = FpdfShoppingListRenderer().render([])
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes
    assert _pdf_page_count(pdf_bytes) == 1


def test_fpdf_renderer_multipage_beyond_100_items() -> None:
    """100+ позиций растягивают документ на несколько страниц."""
    items = [
        (f"Ингредиент №{index}", "г", index * SAMPLE_AMOUNT)
        for index in range(1, MULTIPAGE_ITEM_COUNT + 1)
    ]
    pdf_bytes = FpdfShoppingListRenderer().render(items)
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes
    assert len(pdf_bytes) > MIN_PDF_SIZE
    assert _pdf_page_count(pdf_bytes) >= MIN_MULTIPAGE_PAGES
