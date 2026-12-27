"""Пагинация Foodgram: единый строитель страницы Paginated.

Один типизированный строитель поверх django Paginator для всех
списков (пользователи, подписки, ингредиенты) и один пустой envelope
для заведомо пустых выдач. Раньше сборка envelope дублировалась в
foodgram.dto, recipes.queries и recipes.catalog - теперь элемент-тип
задаёт вызывающий код через generic-параметры, без доменной
привязки. Лента рецептов (recipes.queries.feed) сознательно возвращает
django-страницу моделей: маппинг её строк в Out-схемы требует
viewer_id/storage и живёт в recipes.dto (recipe_list_page).
"""

from collections.abc import Callable
from typing import TypeVar

from django.core.paginator import Paginator
from django.db.models import Model, QuerySet
from dmr.pagination import Page, Paginated

ModelT = TypeVar("ModelT", bound=Model)
OutT = TypeVar("OutT")


def build_page(
    queryset: QuerySet[ModelT],
    *,
    limit: int,
    page: int,
    map_item: Callable[[ModelT], OutT],
) -> Paginated[OutT]:
    """Envelope Paginated поверх django Paginator.

    Лимит и номер страницы приходят из команды, элементы - через
    mapper (своя карточка у каждого списка).
    """
    paginator = Paginator(queryset, limit)
    page_obj = paginator.get_page(page)
    items = [map_item(item) for item in page_obj.object_list]
    return Paginated(
        count=paginator.count,
        num_pages=paginator.num_pages,
        per_page=paginator.per_page,
        page=Page(number=page_obj.number, object_list=items),
    )


def empty_page(
    limit: int,
    *,
    item_type: type[OutT],
) -> Paginated[OutT]:
    """Пустой page (фильтры без viewer'а заведомо ничего не вернут).

    item_type - тип элемента списка вызывающего сервиса: TypeVar нельзя
    вывести из пустого object_list, поэтому элемент-тип задаётся явно
    (у RecipesService это RecipeListOut).
    """
    return Paginated(
        count=0,
        num_pages=1,
        per_page=limit,
        page=Page(number=1, object_list=[]),
    )
