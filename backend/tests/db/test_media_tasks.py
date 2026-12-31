"""Задачи обработки AVIF и триггеры постановки (eager Celery, sqlite).

Задачи вызываются напрямую (тело задачи - обработка); eager-режим
схлопывает countdown отложенного удаления - оригинал удаляется сразу
после успешного обмена. Кодировщик в db-тестах подменяется на
фиктивный (сам кодировщик проверен в tests/infra/test_avif_codec.py);
реальным кодировщиком прогоняется один интеграционный тест.
"""

import io
import random
from typing import Any
from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.core.management import call_command
from PIL import Image

from api.generated.actor import AuthActor
from api.generated.contracts import (
    CreateRecipeCommand,
    UpdateAvatarCommand,
    UpdateRecipeCommand,
)
from api.generated.schemas import RecipeBlockInput, RecipeIngredientInput
from foodgram.infra.di import resolve
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from foodgram.services import profiles
from media.domain.avif import AVIF_CONTENT_TYPE
from media.tasks import convert_to_avif, delete_media_object
from recipes.logic import RecipesService
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeGalleryItem,
)

pytestmark = pytest.mark.db

#: Обложка + image-блок + элемент галереи (видео - мимо).
RECIPE_ENQUEUE_COUNT = 3
#: Аватар + обложка fixture-рецепта + image-блок + галерея.
SCAN_ENQUEUE_COUNT = 4

COVER_KEY = "recipes/{pk}/11111111-1111-4111-8111-111111111111.png"
AVATAR_KEY = "avatars/{pk}/22222222-2222-4222-8222-222222222222.png"
BLOCK_KEY = "recipes/{pk}/attachments/33333333-3333-4333-8333-333333333333.jpg"
GALLERY_KEY = (
    "recipes/{pk}/attachments/44444444-4444-4444-8444-444444444444.jpg"
)
VIDEO_KEY = "recipes/{pk}/attachments/55555555-5555-4555-8555-555555555555.mp4"


def _png_bytes(width: int = 48, height: int = 32) -> bytes:
    """Настоящий PNG со ШУМОМ (плохо сжимается ни PNG, ни AVIF).

    Шум обязателен: плавный градиент PNG сжимает лучше, чем AVIF q60,
    и тест "реальный кодировщик заменяет" стал бы недетерминированным.
    """
    rng = random.Random(42)
    image = Image.new("RGB", (width, height))
    image.putdata(
        [tuple(rng.randbytes(3)) for _ in range(width * height)],
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _fake_encode_tiny(image: Any, **kwargs: Any) -> bytes:
    """Фиктивный кодировщик: результат всегда выигрывает в весе."""
    return b"AVIF!"


def _fake_encode_huge(image: Any, **kwargs: Any) -> bytes:
    """Фиктивный кодировщик: результат всегда тяжелее оригинала."""
    return b"x" * 1_000_000


def _actor(user: User) -> AuthActor:
    return AuthActor(user_id=user.pk, token_key="tok", viewer_id=user.pk)


class TestConvertTask:
    """Тело задачи convert_to_avif: guard'ы, CAS, отложенное удаление."""

    def test_convert_swaps_key_and_removes_original(
        self,
        storage: InMemoryStorage,
        recipe: Recipe,
    ) -> None:
        """Успех: ключ меняется на .avif, оригинал удаляется (eager)."""
        key = recipe.image_key
        storage.put(key=key, content=_png_bytes(), content_type="image/png")

        with patch(
            "media.infra.avif_codec.encode_avif",
            _fake_encode_tiny,
        ):
            reason = convert_to_avif(
                model="recipe.image_key",
                pk=recipe.pk,
                key=key,
            )

        assert reason == "converted"
        recipe.refresh_from_db()
        target = key.rsplit(".", 1)[0] + ".avif"
        assert recipe.image_key == target
        converted = storage.head_object(key=target)
        assert converted is not None
        assert converted.content_type == AVIF_CONTENT_TYPE
        assert storage.get_object(key=target) == b"AVIF!"
        assert storage.head_object(key=key) is None

    def test_convert_with_real_codec(
        self,
        storage: InMemoryStorage,
        recipe: Recipe,
    ) -> None:
        """Настоящий кодировщик: шумовой PNG действительно заменяется."""
        key = recipe.image_key
        storage.put(
            key=key,
            content=_png_bytes(width=320, height=240),
            content_type="image/png",
        )

        reason = convert_to_avif(
            model="recipe.image_key",
            pk=recipe.pk,
            key=key,
        )

        assert reason == "converted"
        recipe.refresh_from_db()
        assert recipe.image_key.endswith(".avif")
        assert storage.head_object(key=key) is None
        converted = storage.head_object(key=recipe.image_key)
        assert converted is not None
        assert converted.content_type == AVIF_CONTENT_TYPE

    def test_not_smaller_keeps_original(
        self,
        storage: InMemoryStorage,
        recipe: Recipe,
    ) -> None:
        """AVIF не меньше оригинала - замены нет, объект цел."""
        key = recipe.image_key
        storage.put(key=key, content=_png_bytes(), content_type="image/png")

        with patch(
            "media.infra.avif_codec.encode_avif",
            _fake_encode_huge,
        ):
            reason = convert_to_avif(
                model="recipe.image_key",
                pk=recipe.pk,
                key=key,
            )

        assert reason == "not-smaller"
        recipe.refresh_from_db()
        assert recipe.image_key == key
        assert storage.head_object(key=key) is not None
        assert storage.head_object(key=f"{key}.avif") is None

    def test_stale_row_keeps_original_and_discards_target(
        self,
        storage: InMemoryStorage,
        recipe: Recipe,
    ) -> None:
        """Гонка: строка сменила ключ между put и CAS.

        Оригинал не удаляется (обмена не было), свежий .avif-объект
        удаляется - на него не ссылается ни одна строка.
        """
        key = recipe.image_key
        storage.put(key=key, content=_png_bytes(), content_type="image/png")

        def race_swap(binding: Any, **kwargs: Any) -> int:
            # Пользователь успел заменить картинку на свой новый ключ
            recipe_pk = kwargs["pk"]
            Recipe.objects.filter(pk=recipe_pk).update(
                image_key=BLOCK_KEY.format(pk=recipe_pk),
            )
            return 0

        with (
            patch("media.infra.avif_codec.encode_avif", _fake_encode_tiny),
            patch("media.services.registry.swap_key", race_swap),
        ):
            reason = convert_to_avif(
                model="recipe.image_key",
                pk=recipe.pk,
                key=key,
            )

        assert reason == "swapped-away"
        recipe.refresh_from_db()
        assert recipe.image_key == BLOCK_KEY.format(pk=recipe.author_id)
        assert storage.head_object(key=key) is not None
        assert storage.head_object(key=key + ".avif") is None

    def test_locked_key_skips(
        self,
        storage: InMemoryStorage,
        recipe: Recipe,
    ) -> None:
        """Блокировка занята (дубликат задачи) - выход без конвертации."""
        key = recipe.image_key
        storage.put(key=key, content=_png_bytes(), content_type="image/png")
        cache.add(f"media:avif:{key}", "1", timeout=600)

        reason = convert_to_avif(
            model="recipe.image_key",
            pk=recipe.pk,
            key=key,
        )

        assert reason == "locked"
        recipe.refresh_from_db()
        assert recipe.image_key == key
        assert storage.head_object(key=key + ".avif") is None

    def test_already_avif_key_skips(self) -> None:
        """Ключ уже .avif - работа не нужна (guard до любых запросов)."""
        assert (
            convert_to_avif(
                model="recipe.image_key",
                pk=1,
                key="recipes/1/done.avif",
            )
            == "already-avif"
        )

    def test_unknown_model_label(self) -> None:
        """Неизвестная метка модели - выход (не ретраится)."""
        assert (
            convert_to_avif(model="galaxy.field", pk=1, key="x/y.png")
            == "unknown-model"
        )

    def test_row_moved_early(self, recipe: Recipe) -> None:
        """Строка больше не ссылается на ключ - выход до конвертации."""
        assert (
            convert_to_avif(
                model="recipe.image_key",
                pk=recipe.pk,
                key="recipes/1/gone.png",
            )
            == "row-moved"
        )

    def test_object_missing(
        self,
        storage: InMemoryStorage,
        recipe: Recipe,
    ) -> None:
        """Объекта в storage нет (PUT не дошёл) - выход без ошибки."""
        key = recipe.image_key

        assert (
            convert_to_avif(
                model="recipe.image_key",
                pk=recipe.pk,
                key=key,
            )
            == "object-missing"
        )

    def test_content_type_not_convertible(
        self,
        storage: InMemoryStorage,
        recipe: Recipe,
    ) -> None:
        """kind=image блок, чей объект - видео, - выход по content-type."""
        key = VIDEO_KEY.format(pk=recipe.author_id)
        storage.put(key=key, content=b"mp4", content_type="video/mp4")
        image_block = RecipeBlock.objects.create(
            recipe=recipe,
            kind=RecipeBlock.KIND_IMAGE,
            object_key=key,
        )

        reason = convert_to_avif(
            model="recipe_block.object_key",
            pk=image_block.pk,
            key=key,
        )

        assert reason == "content-type"
        image_block.refresh_from_db()
        assert image_block.object_key == key


class TestDeleteTask:
    """Отложенное удаление оригинала."""

    def test_delete_removes_unreferenced_object(
        self,
        storage: InMemoryStorage,
    ) -> None:
        """Ключ больше нигде не ссылается - объект удаляется."""
        key = "recipes/1/orphan.png"
        storage.put(key=key, content=b"x", content_type="image/png")

        delete_media_object(key)

        assert storage.head_object(key=key) is None

    def test_delete_keeps_referenced_object(
        self,
        storage: InMemoryStorage,
        recipe: Recipe,
    ) -> None:
        """Строка ещё ссылается на ключ - объект живёт.

        Клиент мог передать один presigned-ключ дважды: объект живёт,
        пока жива любая ссылка.
        """
        key = recipe.image_key
        storage.put(key=key, content=b"x", content_type="image/png")

        delete_media_object(key)

        assert storage.head_object(key=key) is not None


class TestAvatarTrigger:
    """update_avatar ставит задачу после коммита."""

    def test_update_avatar_enqueues_conversion(
        self,
        storage: InMemoryStorage,
        user: User,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Новый аватар -> задача user.avatar_key с тем же ключом."""
        key = AVATAR_KEY.format(pk=user.pk)
        storage.put(key=key, content=b"x", content_type="image/png")

        with (
            patch("media.tasks.convert_to_avif") as mock_task,
            django_capture_on_commit_callbacks(execute=True),
        ):
            profiles.update_avatar(
                user_id=user.pk,
                command=UpdateAvatarCommand(avatar_key=key),
                storage=storage,
            )

        mock_task.delay.assert_called_once_with(
            model="user.avatar_key",
            pk=user.pk,
            key=key,
        )

    def test_update_avatar_avif_key_not_enqueued(
        self,
        storage: InMemoryStorage,
        user: User,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Ключ .avif (уже сконвертирован) - задачи нет."""
        key = AVATAR_KEY.format(pk=user.pk).replace(".png", ".avif")
        storage.put(key=key, content=b"x", content_type="image/avif")

        with (
            patch("media.tasks.convert_to_avif") as mock_task,
            django_capture_on_commit_callbacks(execute=True),
        ):
            profiles.update_avatar(
                user_id=user.pk,
                command=UpdateAvatarCommand(avatar_key=key),
                storage=storage,
            )

        mock_task.delay.assert_not_called()


class TestRecipeTriggers:
    """create/update рецепта ставят задачи: обложка + блоки + галереи."""

    @pytest.fixture(autouse=True)
    def _setup(
        self,
        user: User,
        tag: object,
        ingredient: Ingredient,
        storage: InMemoryStorage,
    ) -> None:
        """Объекты storage под все ключи (тег/ингредиент - фикстуры)."""
        self.user = user
        self.storage = storage
        self.ingredient = ingredient
        for template in (COVER_KEY, BLOCK_KEY, VIDEO_KEY, GALLERY_KEY):
            storage.put(
                key=template.format(pk=user.pk),
                content=b"x",
                content_type="image/png",
            )

    def _service(self) -> RecipesService:
        return resolve(RecipesService)

    def _command(self, cover_key: str) -> CreateRecipeCommand:
        """Команда создания: text/image/video/gallery блоки."""
        return CreateRecipeCommand(
            name="Борщ",
            image_key=cover_key,
            tags=["breakfast"],
            cooking_time=30,
            ingredients=[
                RecipeIngredientInput(id=self.ingredient.pk, amount=100),
            ],
            blocks=[
                RecipeBlockInput(kind="text", text="Сварить"),
                RecipeBlockInput(
                    kind="image",
                    upload_key=BLOCK_KEY.format(pk=self.user.pk),
                ),
                RecipeBlockInput(
                    kind="video",
                    upload_key=VIDEO_KEY.format(pk=self.user.pk),
                ),
                RecipeBlockInput(
                    kind="gallery",
                    items=[GALLERY_KEY.format(pk=self.user.pk)],
                ),
            ],
        )

    def test_create_recipe_enqueues_cover_block_gallery(
        self,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Обложка + image-блок + элемент галереи; видео-блок - нет."""
        cover = COVER_KEY.format(pk=self.user.pk)

        with (
            patch("media.tasks.convert_to_avif") as mock_task,
            django_capture_on_commit_callbacks(execute=True),
        ):
            self._service().create_recipe(
                actor=_actor(self.user),
                command=self._command(cover),
            )

        enqueued = [
            (call.kwargs["model"], call.kwargs["key"])
            for call in mock_task.delay.call_args_list
        ]
        assert ("recipe.image_key", cover) in enqueued
        assert (
            "recipe_block.object_key",
            BLOCK_KEY.format(pk=self.user.pk),
        ) in enqueued
        assert (
            "recipe_gallery_item.object_key",
            GALLERY_KEY.format(pk=self.user.pk),
        ) in enqueued
        assert len(enqueued) == RECIPE_ENQUEUE_COUNT
        assert all(not key.endswith(".mp4") for _, key in enqueued)

    def test_update_recipe_enqueues_new_cover(
        self,
        recipe: Recipe,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """PATCH с новой обложкой -> задача на новый ключ (старый орфан)."""
        new_key = (
            f"recipes/{self.user.pk}/66666666-6666-4666-8666-666666666666.png"
        )
        self.storage.put(
            key=new_key,
            content=b"x",
            content_type="image/png",
        )

        with (
            patch("media.tasks.convert_to_avif") as mock_task,
            django_capture_on_commit_callbacks(execute=True),
        ):
            self._service().update_recipe(
                actor=_actor(self.user),
                command=UpdateRecipeCommand(
                    recipe_id=recipe.pk,
                    image_key=new_key,
                ),
            )

        mock_task.delay.assert_called_once_with(
            model="recipe.image_key",
            pk=recipe.pk,
            key=new_key,
        )


class TestEnqueueCommand:
    """Команда enqueue_media_conversions: скан четырёх полей."""

    def test_scans_all_fields_skips_avif_and_empty(
        self,
        user: User,
        recipe: Recipe,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Не-.avif и непустые ключи четырёх полей; видео и .avif мимо."""
        avatar = AVATAR_KEY.format(pk=user.pk)
        block = BLOCK_KEY.format(pk=user.pk)
        gallery = GALLERY_KEY.format(pk=user.pk)
        video = VIDEO_KEY.format(pk=user.pk)

        # Аватар - напрямую в БД (update_avatar требует HeadObject)
        User.objects.filter(pk=user.pk).update(avatar_key=avatar)
        # Второй рецепт: пустая обложка (сид без фото) и .avif-обложка
        Recipe.objects.create(
            author=user,
            name="Пустая обложка",
            image_key="",
            text="",
            cooking_time=5,
        )
        Recipe.objects.create(
            author=recipe.author,
            name="Уже avif",
            image_key="recipes/9/77777777-7777-4777-8777-777777777777.avif",
            text="",
            cooking_time=5,
        )
        RecipeBlock.objects.create(
            recipe=recipe,
            kind=RecipeBlock.KIND_IMAGE,
            object_key=block,
        )
        RecipeBlock.objects.create(
            recipe=recipe,
            kind=RecipeBlock.KIND_VIDEO,
            object_key=video,
        )
        gallery_block = RecipeBlock.objects.create(
            recipe=recipe,
            kind=RecipeBlock.KIND_GALLERY,
        )
        RecipeGalleryItem.objects.create(
            block=gallery_block,
            object_key=gallery,
        )

        with (
            patch("media.services.enqueue._delay") as mock_delay,
            django_capture_on_commit_callbacks(execute=True),
        ):
            call_command("enqueue_media_conversions")

        enqueued = {
            (call.kwargs["model"], call.kwargs["key"])
            for call in mock_delay.call_args_list
        }
        assert ("user.avatar_key", avatar) in enqueued
        assert ("recipe.image_key", recipe.image_key) in enqueued
        assert ("recipe_block.object_key", block) in enqueued
        assert ("recipe_gallery_item.object_key", gallery) in enqueued
        assert ("recipe_block.object_key", video) not in enqueued
        assert len(enqueued) == SCAN_ENQUEUE_COUNT
