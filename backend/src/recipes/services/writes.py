"""Запись рецептов: создание, правка, удаление (домен recipes).

Сведение политик приложения: ключи и объекты storage (recipes.services.
uploads - схема, foodgram.infra.storage.keys - общие правила), строки
состава и теги (recipes.services.ingredients), блоки контента
(recipes.services.blocks; правила kind/layout - recipes.domain.blocks),
чтение/сборка ответов (recipes.repositories.queries,
recipes.presentation.dto). Активный пользователь -
единственный guard foodgram.services.profiles.require_active_user
(владелец User; раньше recipes держал свою копию в actors.py).
Транзакции здесь: рецепт, состав и блоки сохраняются атомарно, а
объекты storage удаляются только после коммита (transaction.on_commit)
- откат транзакции не должен терять файлы. Публикация через API
ставит подписчикам автора письма kind=new_recipe через порт
OutboxPort В ТОЙ ЖЕ транзакции (сигналов нет: сиды письмо не шлют).
"""

import uuid
from collections.abc import Mapping
from http import HTTPStatus
from typing import Final, cast

from django.conf import settings
from django.db import models, transaction

from api.errors import DomainError, NotFound
from api.generated.contracts import (
    CreateRecipeCommand,
    DeleteRecipeCommand,
    MissingType,
    UpdateRecipeCommand,
)
from api.generated.schemas import RecipeOut
from foodgram.infra.ports import NEW_RECIPE_KIND, MassRecipient, OutboxPort
from foodgram.infra.storage import ObjectStoragePort, keys
from foodgram.models import User
from foodgram.services.profiles import require_active_user
from foodgram.services.recipients import recipients_from_users
from media.services.enqueue import enqueue_avif
from recipes.domain.blocks import preview_text
from recipes.models import Ingredient, Recipe, RecipeIngredient, Tag
from recipes.presentation import dto
from recipes.repositories.queries import (
    recipe_block_links,
    recipe_ingredient_links,
)
from recipes.services import blocks, ingredients, uploads


# Длина имени PATCH-валидации - из поля модели (источник правды один).
# isinstance-сужение вместо cast: get_field() в статике - union
# Field | ForeignObjectRel (у rel нет max_length); pyright без
# django-плагина видит Unknown, mypy - конкретное поле. Вызов на
# импорте - как и прежнее прямое чтение max_length.
def _recipe_name_max_length() -> int:
    """Максимальная длина имени Recipe - из поля модели."""
    field = Recipe._meta.get_field("name")
    if isinstance(field, models.CharField):
        return cast("int", field.max_length)
    raise TypeError("Recipe.name - не CharField")


_RECIPE_NAME_MAX_LENGTH: Final[int] = _recipe_name_max_length()

IngredientRow = tuple[Ingredient, int, uuid.UUID | None]


def create_recipe(
    storage: ObjectStoragePort,
    *,
    user_id: int,
    command: CreateRecipeCommand,
    outbox: OutboxPort,
) -> RecipeOut:
    """Создание: теги по slug, ингредиенты по id, image_key из storage.

    Контент - блоки blocks (минимум 1; порядок массива = order);
    Recipe.text - денормализованное превью из text-блоков. Подписчикам
    автора ставятся письма kind=new_recipe В ТОЙ ЖЕ транзакции
    (откат создания удаляет и их); вызов явный - не сигнал, поэтому
    сиды (пишущие моделями напрямую) письма не порождают. После записи
    ставятся задачи AVIF-конвертации: обложка (здесь) и image-блоки с
    галереями (внутри save_blocks), .delay уходит по on_commit.
    """
    user = require_active_user(user_id)
    uploads.check_image_key(user, command.image_key)
    keys.require_object(storage, key=command.image_key, loc="image_key")
    tags = ingredients.resolve_tags(command.tags)
    rows = ingredients.resolve_ingredients(command.ingredients)
    prepared = blocks.resolve_blocks(storage, user, command.blocks)
    with transaction.atomic():
        recipe = Recipe.objects.create(
            author=user,
            name=command.name,
            image_key=command.image_key,
            text=preview_text(prepared),
            cooking_time=command.cooking_time,
        )
        recipe.tags.set(tags)
        _bulk_ingredients(recipe, rows)
        blocks.save_blocks(recipe, prepared)
        enqueue_avif(
            model="recipe.image_key",
            pk=recipe.pk,
            key=recipe.image_key,
        )
        _notify_subscribers(
            recipe,
            author=user,
            storage=storage,
            outbox=outbox,
        )
        return dto.recipe_out_created(
            recipe,
            author=user,
            tags=tags,
            ingredients=rows,
            storage=storage,
        )


def _notify_subscribers(
    recipe: Recipe,
    *,
    author: User,
    storage: ObjectStoragePort,
    outbox: OutboxPort,
) -> None:
    """Письмо kind=new_recipe каждому подписчику автора (кроме него).

    Кандидаты - подписки на автора; политику допуска (email
    подтверждён + mailouts_enabled + is_active) применяет адаптер
    outbox'а внутри mailings - recipes её не дублирует. Ссылка и
    обложка (только публичный URL storage) - в контексте письма.
    """
    candidates: list[MassRecipient] = recipients_from_users(
        User.objects.filter(subscriptions_from__author_id=author.pk)
        .exclude(pk=author.pk)
        .order_by("id"),
    )
    if not candidates:
        return
    image_url = (
        storage.build_public_url(key=recipe.image_key)
        if recipe.image_key
        else None
    )
    outbox.enqueue_bulk(
        kind=NEW_RECIPE_KIND,
        context={
            "author_name": author.first_name or author.username,
            "recipe_name": recipe.name,
            "recipe_url": f"{settings.BASE_URL}/recipes/{recipe.pk}/",
            "image_url": image_url,
        },
        recipients=candidates,
    )


def update_recipe(
    storage: ObjectStoragePort,
    *,
    user_id: int,
    command: UpdateRecipeCommand,
) -> RecipeOut:
    """PATCH: валидация полей до транзакции + очистка старого image_key."""
    user = require_active_user(user_id)
    recipe = (
        Recipe.objects.filter(id=command.recipe_id)
        .select_related("author")
        .first()
    )
    if recipe is None:
        raise NotFound("recipe not found")
    if _recipe_author_id(recipe) != user.pk:
        raise DomainError(
            "only the author can update the recipe",
            status=HTTPStatus.FORBIDDEN,
        )

    updates = _scalar_updates(storage, user, recipe, command)
    resolved_tags = _optional_tags(command)
    resolved_ingredients = _optional_ingredients(command)
    resolved_blocks = _optional_blocks(storage, user, command)
    if resolved_blocks is not None:
        updates["text"] = preview_text(resolved_blocks)

    old_image_key = recipe.image_key if "image_key" in updates else None

    with transaction.atomic():
        _apply_updates(
            recipe,
            updates,
            resolved_tags,
            resolved_ingredients,
            resolved_blocks,
        )
        if old_image_key is not None:
            # Обложка заменена: задача AVIF-конвертации на новый ключ
            # (image-блоки/галереи ставятся в save_blocks).
            enqueue_avif(
                model="recipe.image_key",
                pk=recipe.pk,
                key=recipe.image_key,
            )
        out = dto.get_recipe_out(recipe.pk, viewer_id=user.pk, storage=storage)

    if old_image_key is not None:
        transaction.on_commit(lambda: keys.safe_delete(storage, old_image_key))
    return out


def delete_recipe(
    storage: ObjectStoragePort,
    *,
    user_id: int,
    command: DeleteRecipeCommand,
) -> None:
    """Удаляет рецепт; объект из storage - после коммита."""
    user = require_active_user(user_id)
    recipe = Recipe.objects.filter(id=command.recipe_id).first()
    if recipe is None:
        raise NotFound("recipe not found")
    if _recipe_author_id(recipe) != user.pk:
        raise DomainError(
            "only the author can delete the recipe",
            status=HTTPStatus.FORBIDDEN,
        )
    image_key = recipe.image_key
    with transaction.atomic():
        locked = Recipe.objects.select_for_update().get(id=command.recipe_id)
        locked.delete()
    transaction.on_commit(lambda: keys.safe_delete(storage, image_key))


def _recipe_author_id(recipe: Recipe) -> int:
    """author_id - attname FK, добавляется метаклассом Django.

    django-stubs объявляет только ``pk: Any``, а плагина для pyright
    нет, поэтому прямой доступ к атрибуту подавлен точечным
    pyright-ignore (единственное такое место для author_id).
    """
    return recipe.author_id  # pyright: ignore


def _scalar_updates(
    storage: ObjectStoragePort,
    user: User,
    recipe: Recipe,
    command: UpdateRecipeCommand,
) -> dict[str, object]:
    """Валидирует переданные скалярные поля PATCH и собирает updates."""
    updates: dict[str, object] = {}
    if not isinstance(command.name, MissingType):
        if not command.name or len(command.name) > _RECIPE_NAME_MAX_LENGTH:
            raise DomainError(
                "invalid recipe name",
                loc=("name",),
                status=HTTPStatus.BAD_REQUEST,
            )
        updates["name"] = command.name

    if not isinstance(command.cooking_time, MissingType):
        if command.cooking_time < 1:
            raise DomainError(
                "cooking_time must be >= 1",
                loc=("cooking_time",),
                status=HTTPStatus.BAD_REQUEST,
            )
        updates["cooking_time"] = command.cooking_time

    new_image_key = command.image_key
    if (
        not isinstance(new_image_key, MissingType)
        and new_image_key != recipe.image_key
    ):
        uploads.check_image_key(user, new_image_key)
        keys.require_object(storage, key=new_image_key, loc="image_key")
        updates["image_key"] = new_image_key

    return updates


def _optional_tags(command: UpdateRecipeCommand) -> list[Tag] | None:
    """Поле tags PATCH: не передано -> None; пустое -> 400."""
    if isinstance(command.tags, MissingType):
        return None
    if not command.tags:
        raise DomainError(
            "tags cannot be empty",
            loc=("tags",),
            status=HTTPStatus.BAD_REQUEST,
        )
    return ingredients.resolve_tags(command.tags)


def _optional_ingredients(
    command: UpdateRecipeCommand,
) -> list[IngredientRow] | None:
    """Поле ingredients PATCH: не передано -> None; пустое -> 400."""
    if isinstance(command.ingredients, MissingType):
        return None
    if not command.ingredients:
        raise DomainError(
            "ingredients cannot be empty",
            loc=("ingredients",),
            status=HTTPStatus.BAD_REQUEST,
        )
    return ingredients.resolve_ingredients(command.ingredients)


def _optional_blocks(
    storage: ObjectStoragePort,
    user: User,
    command: UpdateRecipeCommand,
) -> list[blocks.PreparedBlock] | None:
    """Поле blocks PATCH: не передано -> None; пустое -> 400."""
    if isinstance(command.blocks, MissingType):
        return None
    if not command.blocks:
        raise DomainError(
            "blocks cannot be empty",
            loc=("blocks",),
            status=HTTPStatus.BAD_REQUEST,
        )
    return blocks.resolve_blocks(storage, user, command.blocks)


def _apply_updates(
    recipe: Recipe,
    updates: Mapping[str, object],
    resolved_tags: list[Tag] | None,
    resolved_ingredients: list[IngredientRow] | None,
    resolved_blocks: list[blocks.PreparedBlock] | None,
) -> None:
    """Применяет PATCH в транзакции: скаляры -> теги -> состав -> блоки.

    Состав и блоки переписываются целиком (delete + bulk_create);
    порядок операций сохранён с прежней версии (ошибки в том же порядке).
    """
    if updates:
        for field, value in updates.items():
            setattr(recipe, field, value)
        recipe.save(update_fields=list(updates))
    if resolved_tags is not None:
        recipe.tags.set(resolved_tags)
    if resolved_ingredients is not None:
        recipe_ingredient_links(recipe).all().delete()
        _bulk_ingredients(recipe, resolved_ingredients)
    if resolved_blocks is not None:
        recipe_block_links(recipe).all().delete()
        blocks.save_blocks(recipe, resolved_blocks)


def _bulk_ingredients(
    recipe: Recipe,
    rows: list[IngredientRow],
) -> None:
    """Строки состава одним bulk_create (порядок списка = порядок pk)."""
    RecipeIngredient.objects.bulk_create(
        RecipeIngredient(
            recipe=recipe,
            ingredient=ingredient,
            amount=amount,
            group=group,
        )
        for ingredient, amount, group in rows
    )
