"""Тест дата-миграции 0004: легаси text + RecipeAttachment -> блоки.

Откатывает recipes к 0003, создаёт легаси-данные через исторические
модели, применяет 0004 и проверяет конвертацию: text-блок (order 0) из
непустого text, вложения -> image/video/video_link блоки с продолжением
нумерации order; рецепт без текста - без text-блока.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from foodgram.models import User

pytestmark = pytest.mark.db

PREVIOUS = (
    "recipes",
    "0003_ingredient_created_by_recipeingredient_group_and_more",
)
FINAL = ("recipes", "0004_recipe_blocks")
LEGACY_TEXT = "Рецепт один"
ONLY_TEXT = "Только текст"
#: Ключи обложек легаси-рецептов (хвост UUID различает рецепты)
FULL_IMAGE_KEY = "recipes/{pk}/00000000-0000-0000-0000-000000000001.png"
TEXT_ONLY_IMAGE_KEY = "recipes/{pk}/00000000-0000-0000-0000-000000000002.png"
NO_TEXT_IMAGE_KEY = "recipes/{pk}/00000000-0000-0000-0000-000000000003.png"


@pytest.mark.django_db(transaction=True)
def test_data_migration_converts_legacy_to_blocks(user: User) -> None:
    """Легаси text/attachments конвертируются в блоки контента."""
    # --- откат recipes к 0003 (модель RecipeAttachment существует) ---
    executor = MigrationExecutor(connection)
    executor.migrate((PREVIOUS,))
    try:
        legacy_apps = executor.loader.project_state([PREVIOUS]).apps
        legacy_recipe = legacy_apps.get_model("recipes", "Recipe")
        legacy_attachment = legacy_apps.get_model(
            "recipes",
            "RecipeAttachment",
        )

        recipe_full = legacy_recipe.objects.create(
            author_id=user.pk,
            name="Полный",
            image_key=FULL_IMAGE_KEY.format(pk=user.pk),
            text=LEGACY_TEXT,
            cooking_time=10,
        )
        legacy_attachment.objects.create(
            recipe=recipe_full,
            kind="image",
            object_key=f"recipes/{user.pk}/attachments/aaaa.png",
            order=0,
        )
        legacy_attachment.objects.create(
            recipe=recipe_full,
            kind="video",
            object_key=f"recipes/{user.pk}/attachments/bbbb.mp4",
            order=1,
        )
        legacy_attachment.objects.create(
            recipe=recipe_full,
            kind="link",
            url="https://www.youtube.com/watch?v=gKQHCU-8Hgw",
            order=2,
        )

        recipe_text_only = legacy_recipe.objects.create(
            author_id=user.pk,
            name="Только текст",
            image_key=TEXT_ONLY_IMAGE_KEY.format(pk=user.pk),
            text=ONLY_TEXT,
            cooking_time=10,
        )
        recipe_no_text = legacy_recipe.objects.create(
            author_id=user.pk,
            name="Без текста",
            image_key=NO_TEXT_IMAGE_KEY.format(pk=user.pk),
            text="",
            cooking_time=10,
        )
        legacy_attachment.objects.create(
            recipe=recipe_no_text,
            kind="link",
            url="https://example.com/video",
            order=0,
        )
    finally:
        # --- вперёд на 0004 (дата-миграция конвертирует легаси) ---
        executor = MigrationExecutor(connection)
        executor.migrate((FINAL,))

    migrated_apps = executor.loader.project_state([FINAL]).apps
    block_model = migrated_apps.get_model("recipes", "RecipeBlock")
    gallery_item_model = migrated_apps.get_model(
        "recipes",
        "RecipeGalleryItem",
    )

    # Полный рецепт: text(0) + image(1) + video(2) + video_link(3)
    # Сравнение по pk: recipe_full - историческая модель из состояния
    # миграции 0003, а block_model - из текущего состояния; Django
    # запрещает фильтр экземпляром несовместимого класса модели.
    blocks = block_model.objects.filter(recipe_id=recipe_full.pk).order_by(
        "order",
    )
    assert [(block.kind, block.order) for block in blocks] == [
        ("text", 0),
        ("image", 1),
        ("video", 2),
        ("video_link", 3),
    ]
    assert blocks[0].text == LEGACY_TEXT
    assert blocks[1].object_key.endswith("aaaa.png")
    assert blocks[2].object_key.endswith("bbbb.mp4")
    assert blocks[3].url == "https://www.youtube.com/watch?v=gKQHCU-8Hgw"

    # Только текст: один text-блок, галерей нет
    text_blocks = block_model.objects.filter(recipe_id=recipe_text_only.pk)
    assert text_blocks.count() == 1
    assert text_blocks.get().kind == "text"
    assert gallery_item_model.objects.count() == 0

    # Без текста: text-блока нет, link -> video_link с order 0
    no_text_blocks = block_model.objects.filter(recipe_id=recipe_no_text.pk)
    assert [(block.kind, block.order) for block in no_text_blocks] == [
        ("video_link", 0),
    ]
    assert not block_model.objects.filter(
        recipe_id=recipe_no_text.pk,
        kind="text",
    ).exists()
