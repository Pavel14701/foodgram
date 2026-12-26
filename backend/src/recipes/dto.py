"""Сборка DTO рецепта из моделей — единый источник для recipes и cart.

Кросс-апп импорт сервисов запрещён, поэтому оба сервиса используют эти
чистые функции: хранилище передаётся параметром (``ObjectStoragePort``),
запросы и ошибки не зависят от конкретного сервиса.

RecipeOut (детальный просмотр) содержит attachments; RecipeListOut
(список рецептов) — нет: вложения отдаются только в детальном просмотре.
Ингредиенты в обеих формах отдаются с alternatives (группы
взаимозаменяемых строк RecipeIngredient.group).
"""

from typing import TYPE_CHECKING, Literal, cast

from django.db.models import Exists, OuterRef, QuerySet

from api.errors import NotFound
from api.generated.schemas import (
    RecipeAttachmentOut,
    RecipeIngredientAlternativeOut,
    RecipeIngredientOut,
    RecipeListOut,
    RecipeOut,
    TagOut,
    UserPublicOut,
)
from cart.models import Favorite, ShoppingCart
from foodgram.infra.storage import ObjectStoragePort
from foodgram.models import Subscription
from recipes.models import Recipe, RecipeAttachment, RecipeIngredient

if TYPE_CHECKING:
    import uuid

    from django.db.models.fields.related_descriptors import RelatedManager

    from foodgram.models import User


def recipe_queryset(viewer_id: int | None) -> QuerySet[Recipe]:
    """Рецепты с автором/тегами/ингредиентами/вложениями и флагами viewer'а.

    ``viewer_id is None`` — анонимный просмотр: флаги не аннотируются.
    """
    queryset = Recipe.objects.select_related("author").prefetch_related(
        "tags",
        "recipe_ingredients__ingredient",
        "attachments",
    )
    if viewer_id is None:
        return queryset
    return queryset.annotate(
        fav=Exists(
            Favorite.objects.filter(
                user_id=viewer_id,
                recipe=OuterRef("pk"),
            ),
        ),
        cart=Exists(
            ShoppingCart.objects.filter(
                user_id=viewer_id,
                recipe=OuterRef("pk"),
            ),
        ),
        subs=Exists(
            Subscription.objects.filter(
                user_id=viewer_id,
                author=OuterRef("author_id"),
            ),
        ),
    )


def user_public(
    user: User,
    *,
    is_subscribed: bool,
    storage: ObjectStoragePort,
) -> UserPublicOut:
    """Карточка автора внутри RecipeOut (avatar — публичный URL)."""
    return UserPublicOut(
        id=user.pk,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        is_subscribed=is_subscribed,
        avatar=(
            storage.build_public_url(key=user.avatar_key)
            if user.avatar_key
            else None
        ),
    )


def recipe_ingredient_alternative_out(
    link: RecipeIngredient,
) -> RecipeIngredientAlternativeOut:
    """Альтернативная строка состава (без вложенных alternatives)."""
    return RecipeIngredientAlternativeOut(
        id=link.ingredient.pk,
        name=link.ingredient.name,
        measurement_unit=link.ingredient.measurement_unit,
        amount=link.amount,
    )


def recipe_ingredient_outs(
    recipe: Recipe,
) -> list[RecipeIngredientOut]:
    """Строки состава с alternatives (группы RecipeIngredient.group).

    Группа отдаётся ОДНОЙ строкой: первая по pk — основная, остальные —
    в её alternatives. Строки без group — обычные (alternatives: []).
    """
    links = sorted(
        recipe_ingredient_links(recipe).all(), key=lambda link: link.pk
    )
    rows_by_group: dict[uuid.UUID, list[RecipeIngredient]] = {}
    for link in links:
        if link.group is not None:
            rows_by_group.setdefault(link.group, []).append(link)
    outs: list[RecipeIngredientOut] = []
    for link in links:
        group_rows = (
            rows_by_group.get(link.group, []) if link.group is not None else []
        )
        if group_rows and group_rows[0].pk != link.pk:
            # не первичная строка группы — уже показана в alternatives
            continue
        alternatives = group_rows[1:] if group_rows else []
        outs.append(
            RecipeIngredientOut(
                id=link.ingredient.pk,
                name=link.ingredient.name,
                measurement_unit=link.ingredient.measurement_unit,
                amount=link.amount,
                alternatives=[
                    recipe_ingredient_alternative_out(row)
                    for row in alternatives
                ],
            ),
        )
    return outs


def attachment_out(
    attachment: RecipeAttachment,
    storage: ObjectStoragePort,
) -> RecipeAttachmentOut:
    """Вложение рецепта: url загруженных файлов — публичный URL storage."""
    url = (
        attachment.url
        if attachment.kind == RecipeAttachment.KIND_LINK
        else storage.build_public_url(key=attachment.object_key or "")
    ) or ""
    return RecipeAttachmentOut(
        id=attachment.pk,
        # kind ограничен choices модели — сужаем str до Literal контракта
        kind=cast(
            'Literal["image", "video", "link"]',
            attachment.kind,
        ),
        url=url,
        order=attachment.order,
    )


def attachment_outs(
    recipe: Recipe,
    storage: ObjectStoragePort,
) -> list[RecipeAttachmentOut]:
    """Вложения рецепта в порядке (order, id)."""
    return [
        attachment_out(attachment, storage)
        for attachment in recipe.attachments.all()
    ]


def recipe_ingredient_links(
    recipe: Recipe,
) -> RelatedManager[RecipeIngredient]:
    """recipe_ingredients — reverse-FK менеджер от метакласса Django.

    Атрибута нет ни в django-stubs, ни в исходнике модели (related_name
    резолвит только плагин mypy), поэтому точечный pyright-ignore;
    аннотация возврата сохраняет типизацию .all().
    """
    return recipe.recipe_ingredients  # pyright: ignore


def recipe_out(
    recipe: Recipe,
    *,
    viewer_id: int | None,
    storage: ObjectStoragePort,
) -> RecipeOut:
    """RecipeOut из загруженного рецепта (recipe_queryset + recipe)."""
    is_favorited = bool(getattr(recipe, "fav", False))
    is_in_shopping_cart = bool(getattr(recipe, "cart", False))
    author_subscribed = bool(getattr(recipe, "subs", False))
    if viewer_id is None:
        is_favorited = False
        is_in_shopping_cart = False
        author_subscribed = False
    return RecipeOut(
        id=recipe.pk,
        name=recipe.name,
        image=storage.build_public_url(key=recipe.image_key),
        text=recipe.text,
        cooking_time=recipe.cooking_time,
        tags=[
            TagOut(id=tag.pk, name=tag.name, slug=tag.slug)
            for tag in recipe.tags.all()
        ],
        author=user_public(
            recipe.author,
            is_subscribed=author_subscribed,
            storage=storage,
        ),
        ingredients=recipe_ingredient_outs(recipe),
        attachments=attachment_outs(recipe, storage),
        is_favorited=is_favorited,
        is_in_shopping_cart=is_in_shopping_cart,
    )


def recipe_list_out(
    recipe: Recipe,
    *,
    viewer_id: int | None,
    storage: ObjectStoragePort,
) -> RecipeListOut:
    """RecipeListOut для списка: как recipe_out, но БЕЗ attachments."""
    is_favorited = bool(getattr(recipe, "fav", False))
    is_in_shopping_cart = bool(getattr(recipe, "cart", False))
    author_subscribed = bool(getattr(recipe, "subs", False))
    if viewer_id is None:
        is_favorited = False
        is_in_shopping_cart = False
        author_subscribed = False
    return RecipeListOut(
        id=recipe.pk,
        name=recipe.name,
        image=storage.build_public_url(key=recipe.image_key),
        text=recipe.text,
        cooking_time=recipe.cooking_time,
        tags=[
            TagOut(id=tag.pk, name=tag.name, slug=tag.slug)
            for tag in recipe.tags.all()
        ],
        author=user_public(
            recipe.author,
            is_subscribed=author_subscribed,
            storage=storage,
        ),
        ingredients=recipe_ingredient_outs(recipe),
        is_favorited=is_favorited,
        is_in_shopping_cart=is_in_shopping_cart,
    )


def get_recipe_out(
    recipe_id: int,
    *,
    viewer_id: int | None,
    storage: ObjectStoragePort,
) -> RecipeOut:
    """Рецепт по id; отсутствует → NotFound (404)."""
    recipe = recipe_queryset(viewer_id).filter(id=recipe_id).first()
    if recipe is None:
        raise NotFound("recipe not found")
    return recipe_out(recipe, viewer_id=viewer_id, storage=storage)
