"""Сборка DTO рецепта из моделей — единый источник для recipes и cart.

Кросс-апп импорт сервисов запрещён, поэтому оба сервиса используют эти
чистые функции: хранилище передаётся параметром (``ObjectStoragePort``),
запросы и ошибки не зависят от конкретного сервиса.
"""

from typing import TYPE_CHECKING

from django.db.models import Exists, OuterRef, QuerySet

from api.errors import NotFound
from api.generated.schemas import (
    RecipeIngredientOut,
    RecipeOut,
    TagOut,
    UserPublicOut,
)
from cart.models import Favorite, ShoppingCart
from foodgram.infra.storage import ObjectStoragePort
from foodgram.models import Subscription
from recipes.models import Recipe, RecipeIngredient

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager

    from foodgram.models import User


def recipe_queryset(viewer_id: int | None) -> QuerySet[Recipe]:
    """Рецепты с автором/тегами/ингредиентами и флагами viewer'а.

    ``viewer_id is None`` — анонимный просмотр: флаги не аннотируются.
    """
    queryset = Recipe.objects.select_related("author").prefetch_related(
        "tags",
        "recipe_ingredients__ingredient",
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


def recipe_ingredient_out(link: RecipeIngredient) -> RecipeIngredientOut:
    """Строка состава рецепта."""
    return RecipeIngredientOut(
        id=link.ingredient.pk,
        name=link.ingredient.name,
        measurement_unit=link.ingredient.measurement_unit,
        amount=link.amount,
    )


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
    """RecipeOut из загруженного рецепта (get_recipe_queryset + recipe)."""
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
        ingredients=[
            recipe_ingredient_out(link)
            for link in recipe_ingredient_links(recipe).all()
        ],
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
