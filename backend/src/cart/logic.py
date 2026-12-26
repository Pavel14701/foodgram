"""Доменная логика «избранное и список покупок» (приложение cart).

CartService: добавление/удаление связок «пользователь ↔ рецепт» и
PDF-выгрузка корзины. Раньше логика жила в сервисном слое recipes;
слой services/ расформирован — доменная логика живёт внутри своего
приложения (``logic.py``).

RecipeOut эндпоинты cart возвращают целиком (контракт API), поэтому
сборка DTO дублируется здесь локально: кросс-аппный импорт СЕРВИСОВ
запрещён, модели же чужих доменов (recipes.Recipe,
foodgram.Subscription) импортируются штатно — на чтение для аннотаций
per-user флагов. Общие model-level хелперы остаются в своём домене.
"""

from collections.abc import Iterable
from typing import TYPE_CHECKING
from uuid import UUID

from django.db import IntegrityError, transaction

from api.errors import (
    AlreadyExists,
    DomainError,
    NotFound,
)
from api.generated.actor import AuthActor
from api.generated.contracts import (
    AddFavoriteCommand,
    AddToShoppingCartCommand,
    RemoveFavoriteCommand,
    RemoveFromShoppingCartCommand,
)
from api.generated.schemas import (
    RecipeOut,
    UserPublicOut,
)
from cart.models import Favorite, ShoppingCart
from foodgram.infra.ports import (
    IngredientAmount,
    ShoppingListDocument,
    ShoppingListIngredient,
    ShoppingListPdfRendererPort,
    ShoppingListRecipe,
)
from foodgram.infra.storage import ObjectStoragePort
from foodgram.models import User
from recipes import dto
from recipes.models import Recipe, RecipeIngredient

if TYPE_CHECKING:
    pass


# --- сборка документа «Список покупок» -----------------------------------


def _ingredient_key(row: RecipeIngredient) -> tuple[str, str]:
    """Ключ агрегации ингредиента: (название, единица измерения)."""
    return (
        str(row.ingredient.name),
        str(row.ingredient.measurement_unit),
    )


def _ingredient_amount(row: RecipeIngredient) -> IngredientAmount:
    """Ингредиент с количеством — элемент состава рецепта."""
    name, unit = _ingredient_key(row)
    return IngredientAmount(name=name, unit=unit, amount=int(row.amount))


def _sorted_amounts(
    bucket: dict[tuple[str, str], int],
) -> tuple[IngredientAmount, ...]:
    """Альтернативы строки: сортировка по алфавиту."""
    return tuple(
        IngredientAmount(
            name=alt_name,
            unit=alt_unit,
            amount=alt_amount,
        )
        for (alt_name, alt_unit), alt_amount in sorted(
            bucket.items(),
            key=lambda item: item[0][0].casefold(),
        )
    )


def _summarize_ingredients(
    rows: Iterable[RecipeIngredient],
) -> tuple[ShoppingListIngredient, ...]:
    """Сводка корзины: суммирование и алфавитный порядок.

    Одинаковые ингредиенты суммируются, список сортируется по
    алфавиту. Взаимозаменяемые ингредиенты (строки одного рецепта с
    общим group-UUID; основная — с меньшим pk) отдельной строкой не
    выделяются: их количество прилипает к основной строке группы и
    показывается в PDF после «или» серым курсивом.
    """
    primary_by_group: dict[tuple[int, UUID], RecipeIngredient] = {}
    for row in rows:
        if row.group is not None:
            primary_by_group.setdefault((row.recipe_id, row.group), row)
    totals: dict[tuple[str, str], int] = {}
    alternatives: dict[tuple[str, str], dict[tuple[str, str], int]] = {}
    for row in rows:
        key = _ingredient_key(row)
        group = row.group
        if group is not None:
            primary = primary_by_group[(row.recipe_id, group)]
            if primary.pk != row.pk:
                primary_key = _ingredient_key(primary)
                bucket = alternatives.setdefault(primary_key, {})
                bucket[key] = bucket.get(key, 0) + int(row.amount)
                continue
        totals[key] = totals.get(key, 0) + int(row.amount)
    return tuple(
        ShoppingListIngredient(
            name=name,
            unit=unit,
            amount=amount,
            alternatives=_sorted_amounts(
                alternatives.get((name, unit), {}),
            ),
        )
        for (name, unit), amount in sorted(
            totals.items(),
            key=lambda item: item[0][0].casefold(),
        )
    )


def _recipe_ingredients(
    rows: Iterable[RecipeIngredient],
) -> tuple[IngredientAmount, ...]:
    """Состав рецепта в исходном порядке строк.

    Альтернативы группы (общий group-UUID) прилипают к основной
    строке (меньший pk) и показываются в PDF после «или»; строки
    без альтернатив остаются простым IngredientAmount.
    """
    primary_by_group: dict[UUID, RecipeIngredient] = {}
    for row in rows:
        if row.group is not None:
            primary_by_group.setdefault(row.group, row)
    alternatives: dict[int, list[IngredientAmount]] = {}
    lines_by_pk: dict[int, IngredientAmount] = {}
    order: list[int] = []
    for row in rows:
        if row.group is not None:
            primary = primary_by_group[row.group]
            if primary.pk != row.pk:
                alternatives.setdefault(primary.pk, []).append(
                    _ingredient_amount(row)
                )
                continue
        lines_by_pk[row.pk] = _ingredient_amount(row)
        order.append(row.pk)
    lines: list[IngredientAmount] = []
    for pk in order:
        group_alternatives = tuple(alternatives.get(pk, ()))
        if group_alternatives:
            base = lines_by_pk[pk]
            lines.append(
                ShoppingListIngredient(
                    name=base.name,
                    unit=base.unit,
                    amount=base.amount,
                    alternatives=group_alternatives,
                )
            )
        else:
            lines.append(lines_by_pk[pk])
    return tuple(lines)


def _cart_recipes(
    rows: Iterable[RecipeIngredient],
) -> tuple[ShoppingListRecipe, ...]:
    """Рецепты корзины (по pk): название, автор, время и состав."""
    rows_by_recipe: dict[int, list[RecipeIngredient]] = {}
    for row in rows:
        rows_by_recipe.setdefault(row.recipe_id, []).append(row)
    recipes = (
        Recipe.objects.filter(
            id__in=rows_by_recipe,
        )
        .select_related("author")
        .order_by("pk")
    )
    return tuple(
        ShoppingListRecipe(
            name=recipe.name,
            author=recipe.author.username,
            cooking_time=int(recipe.cooking_time),
            ingredients=_recipe_ingredients(
                rows_by_recipe.get(recipe.pk, ()),
            ),
        )
        for recipe in recipes
    )


class CartService:
    """Избранное + список покупок + PDF-выгрузка."""

    def __init__(
        self,
        storage: ObjectStoragePort,
        pdf_renderer: ShoppingListPdfRendererPort,
    ) -> None:
        self._storage = storage
        self._pdf_renderer = pdf_renderer

    # --- favorites --------------------------------------------------------

    def add_favorite(
        self, *, actor: AuthActor, command: AddFavoriteCommand
    ) -> RecipeOut:
        """Добавляет в избранное; повторно → 400."""
        user = self._require_user(actor.user_id)
        return self._add_link(user, command.recipe_id, Favorite)

    def remove_favorite(
        self, *, actor: AuthActor, command: RemoveFavoriteCommand
    ) -> None:
        """Удаляет из избранного; не было → 400."""
        self._remove_link(actor.user_id, command.recipe_id, Favorite)

    # --- shopping cart ------------------------------------------------------

    def add_to_shopping_cart(
        self, *, actor: AuthActor, command: AddToShoppingCartCommand
    ) -> RecipeOut:
        """Добавляет в корзину; повторно → 400."""
        user = self._require_user(actor.user_id)
        return self._add_link(user, command.recipe_id, ShoppingCart)

    def remove_from_shopping_cart(
        self, *, actor: AuthActor, command: RemoveFromShoppingCartCommand
    ) -> None:
        """Удаляет из корзины; не было → 400."""
        self._remove_link(actor.user_id, command.recipe_id, ShoppingCart)

    # --- cart download -------------------------------------------------------
    def download_shopping_cart(self, *, actor: AuthActor) -> bytes:
        """PDF-список покупок; пустая корзина → валидный пустой PDF."""
        user = self._require_user(actor.user_id)
        recipe_ids = list(
            Recipe.objects.filter(
                in_carts__user_id=actor.user_id,
            )
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        rows: list[RecipeIngredient] = []
        if recipe_ids:
            rows = list(
                RecipeIngredient.objects.filter(
                    recipe_id__in=recipe_ids,
                )
                .select_related("ingredient")
                .order_by("pk")
            )
        document = ShoppingListDocument(
            owner_username=user.username,
            owner_email=user.email,
            ingredients=_summarize_ingredients(rows),
            recipes=_cart_recipes(rows),
        )
        return self._pdf_renderer.render(document)

    # --- internals -----------------------------------------------------------

    def _require_user(self, user_id: int) -> User:
        """Загружает активного пользователя; 401 если нет."""
        user = User.objects.filter(id=user_id).first()
        if user is None or not user.is_active:
            raise DomainError("user is not active", status=401)
        return user

    def _add_link(
        self,
        user: User,
        recipe_id: int,
        model: type[Favorite] | type[ShoppingCart],
    ) -> RecipeOut:
        recipe = Recipe.objects.filter(id=recipe_id).first()
        if recipe is None:
            raise NotFound("recipe not found")
        try:
            with transaction.atomic():
                model.objects.create(
                    user=user,
                    recipe_id=recipe_id,
                )
        except IntegrityError as err:
            raise AlreadyExists("already added") from err
        return self._get_recipe_out(recipe_id, viewer_id=user.pk)

    def _remove_link(
        self,
        user_id: int,
        recipe_id: int,
        model: type[Favorite] | type[ShoppingCart],
    ) -> None:
        if not Recipe.objects.filter(id=recipe_id).exists():
            raise NotFound("recipe not found")
        deleted, _ = model.objects.filter(
            user_id=user_id,
            recipe_id=recipe_id,
        ).delete()
        if deleted == 0:
            raise DomainError("nothing to remove", status=400)

    def _get_recipe_out(
        self, recipe_id: int, *, viewer_id: int | None
    ) -> RecipeOut:
        """Единая сборка RecipeOut — recipes/dto.py (общая с recipes)."""
        return dto.get_recipe_out(
            recipe_id,
            viewer_id=viewer_id,
            storage=self._storage,
        )

    def _image_url(self, key: str) -> str:
        return self._storage.build_public_url(key=key)

    def _user_public(
        self,
        user: User,
        *,
        is_subscribed: bool,
    ) -> UserPublicOut:
        """Единая сборка карточки автора — recipes/dto.py."""
        return dto.user_public(
            user,
            is_subscribed=is_subscribed,
            storage=self._storage,
        )

    def _recipe_out(
        self,
        recipe: Recipe,
        viewer_id: int | None,
    ) -> RecipeOut:
        """Единая сборка RecipeOut — recipes/dto.py."""
        return dto.recipe_out(
            recipe,
            viewer_id=viewer_id,
            storage=self._storage,
        )
