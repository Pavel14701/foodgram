"""Чтение рецептов из БД: queryset'ы и фильтры ленты.

Маппинг строк в Out-схемы здесь не делается (см.
recipes.presentation.dto): ``feed`` возвращает django-страницу моделей
(маппинг в envelope Paginated - recipes.presentation.dto.
recipe_list_page, т.к. сборка карточек требует viewer_id/storage),
пустой envelope - api.pagination.empty_page (единый строитель),
``recipe_queryset`` - заготовка с
select_related/prefetch_related и per-user флагами (Exists по
cart-моделям; штатный кросс-аппный импорт моделей, импорт СЕРВИСОВ
чужого приложения запрещён).
"""

from typing import TYPE_CHECKING

from django.core.paginator import Page as DjangoPage
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, QuerySet

from api.generated.contracts import ListRecipesCommand, MissingType
from cart.models import Favorite, ShoppingCart
from foodgram.models import Subscription
from recipes.models import Recipe, RecipeBlock, RecipeIngredient

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager


def recipe_queryset(viewer_id: int | None) -> QuerySet[Recipe]:
    """Рецепты с автором/тегами/ингредиентами/блоками и флагами viewer'а.

    ``viewer_id is None`` - анонимный просмотр: флаги не аннотируются.
    """
    queryset = Recipe.objects.select_related("author").prefetch_related(
        "tags",
        "recipe_ingredients__ingredient",
        "blocks__items",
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


def feed(
    command: ListRecipesCommand,
    viewer_id: int | None,
) -> DjangoPage[Recipe]:
    """Лента рецептов: фильтры команды + сортировка + страница.

    Теги - OR: рецепт попадает в выдачу, если у него есть хотя бы один
    из выбранных slug'ов (классическая семантика Foodgram), фильтры
    is_favorited/is_in_shopping_cart - по аннотациям viewer'а
    (is_favorited при анонимном просмотре отсекается фасадом).
    """
    queryset = recipe_queryset(viewer_id)
    if not isinstance(command.author, MissingType):
        queryset = queryset.filter(author_id=command.author)
    if command.tags:
        queryset = queryset.filter(tags__slug__in=command.tags).distinct()
    if command.is_favorited:
        queryset = queryset.filter(**{"fav": True})
    if command.is_in_shopping_cart:
        queryset = queryset.filter(**{"cart": True})
    queryset = queryset.order_by("-created_at", "-id")
    paginator = Paginator(queryset, command.limit)
    return paginator.get_page(command.page)


def recipe_ingredient_links(
    recipe: Recipe,
) -> RelatedManager[RecipeIngredient]:
    """recipe_ingredients - reverse-FK менеджер от метакласса Django.

    Атрибута нет ни в django-stubs, ни в исходнике модели (related_name
    резолвит только плагин mypy), поэтому точечный pyright-ignore;
    аннотация возврата сохраняет типизацию .all().
    """
    return recipe.recipe_ingredients  # pyright: ignore


def recipe_block_links(recipe: Recipe) -> RelatedManager[RecipeBlock]:
    """Reverse-FK менеджер blocks от метакласса Django.

    Зеркало recipe_ingredient_links: related_name="blocks" отсутствует
    и в django-stubs, и в исходнике модели (его резолвит только плагин
    mypy), поэтому точечный pyright-ignore; типизация возврата даёт
    .all()/save-сценариям строгие QuerySet[RecipeBlock].
    """
    return recipe.blocks  # pyright: ignore
