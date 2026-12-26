"""Пагинация Foodgram: envelope Paginated + параметры page/limit."""

from collections.abc import Callable, Sequence
from typing import Any

from django.core.paginator import Paginator
from dmr.pagination import Page, Paginated

PAGE_SIZE = 6
# ?limit=N из контракта: min 1, max 100, default 6
PAGE_SIZE_QUERY_PARAM = "limit"
MAX_PAGE_SIZE = 100


def clamp_limit(limit: int) -> int:
    """Limit из query → [1, MAX_PAGE_SIZE]."""
    return max(1, min(limit, MAX_PAGE_SIZE))


def build_page(
    queryset: Sequence[Any],
    page: int,
    limit: int,
    *,
    map_item: Callable[[Any], Any] | None = None,
) -> Paginated:  # type: ignore[type-arg]
    """Envelope Paginated поверх django Paginator.

    Item-тип задаёт вызывающий сервис (RecipeOut/UserPublicOut/...).
    """
    paginator: Paginator[Any] = Paginator(queryset, clamp_limit(limit))
    page_obj = paginator.get_page(page)
    items = list(page_obj.object_list)
    if map_item is not None:
        items = [map_item(item) for item in items]
    return Paginated(
        count=paginator.count,
        num_pages=paginator.num_pages,
        per_page=paginator.per_page,
        page=Page(number=page_obj.number, object_list=items),
    )


def empty_page(limit: int) -> Paginated:  # type: ignore[type-arg]
    """Пустой page (is_favorited/is_in_shopping_cart без viewer)."""
    return Paginated(
        count=0,
        num_pages=1,
        per_page=clamp_limit(limit),
        page=Page(number=1, object_list=[]),
    )
