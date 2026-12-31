"""Сборка Out-схем (DTO) из моделей - единый источник для recipes и cart.

Кросс-апп импорт сервисов запрещён, поэтому оба сервиса используют эти
чистые функции: хранилище передаётся параметром (``ObjectStoragePort``),
запросы и ошибки не зависят от конкретного сервиса. Ни фасады
(recipes.logic), ни слои services/repositories (writes/catalog и
прочие) не собирают ответы сами - маппинг Model/Row -> Out живёт
только здесь.

Карточка автора (user_public) - исключение: ЕДИНСТВЕННАЯ реализация
живёт в foodgram.presentation.dto (карточки пользователя не должны
расходиться между /users/, подписками и лентой рецептов), здесь она
реэкспортируется для сборки RecipeOut. Storage-хелперы (публичный URL) - общие,
foodgram.infra.storage.keys.

RecipeOut (детальный просмотр) содержит blocks (блоки контента);
RecipeListOut (список рецептов) - нет: блоки отдаются только в
детальном просмотре. Поле text в обеих формах - денормализованное
превью (конкатенация текстов text-блоков, см.
recipes.domain.blocks).
Ингредиенты в обеих формах отдаются с alternatives (группы
взаимозаменяемых строк RecipeIngredient.group).
"""

from collections.abc import Mapping
from typing import TYPE_CHECKING, Literal, cast

import msgspec
from django.core.paginator import Page as DjangoPage

from api.errors import NotFound
from api.generated.schemas import (
    IngredientOut,
    RecipeBlockOut,
    RecipeGalleryItemOut,
    RecipeIngredientAlternativeOut,
    RecipeIngredientOut,
    RecipeListOut,
    RecipeOut,
    TagOut,
)
from api.pagination import Page, Paginated
from foodgram.infra.storage import ObjectStoragePort, keys
from foodgram.presentation.dto import user_public as user_public
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeGalleryItem,
    RecipeIngredient,
    Tag,
)
from recipes.repositories.queries import (
    recipe_ingredient_links,
    recipe_queryset,
)

if TYPE_CHECKING:
    import uuid

    from foodgram.models import User


def tag_out(tag: Tag) -> TagOut:
    """Справочник тегов (id/name/slug)."""
    return TagOut(id=tag.pk, name=tag.name, slug=tag.slug)


def ingredient_out(ingredient: Ingredient) -> IngredientOut:
    """Справочник ингредиентов (id/name/measurement_unit)."""
    return IngredientOut(
        id=ingredient.pk,
        name=ingredient.name,
        measurement_unit=ingredient.measurement_unit,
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

    Группа отдаётся ОДНОЙ строкой: первая по pk - основная, остальные -
    в её alternatives. Строки без group - обычные (alternatives: []).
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
            # не первичная строка группы - уже показана в alternatives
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


def gallery_item_out(
    gallery_item: RecipeGalleryItem,
    storage: ObjectStoragePort,
) -> RecipeGalleryItemOut:
    """Изображение галереи: url - публичный URL объекта в storage."""
    return RecipeGalleryItemOut(
        id=gallery_item.pk,
        url=keys.public_url(storage, str(gallery_item.object_key)),
        order=gallery_item.order,
    )


BlockLayout = Literal[
    "normal",
    "wide",
    "float_left",
    "float_right",
    "strip",
    "carousel",
    "collage",
]


def block_layout_out(
    block: RecipeBlock,
    kind: str,
) -> BlockLayout | msgspec.UnsetType:
    """Layout для RecipeBlockOut: только у kind=image|gallery, прочие - UNSET.

    UNSET при encode опускается msgspec'ом - ключа layout нет в JSON
    (контракт: поле только у image- и gallery-блоков). Значение из БД
    валидно по choices модели; str -> Literal закрывает cast.
    """
    if kind not in (
        RecipeBlock.KIND_IMAGE,
        RecipeBlock.KIND_GALLERY,
    ):
        return msgspec.UNSET
    return cast(BlockLayout, block.layout)


def block_out(
    block: RecipeBlock,
    storage: ObjectStoragePort,
) -> RecipeBlockOut:
    """Блок контента: payload по kind (text/url/items), прочие поля UNSET.

    url загруженных файлов (kind=image|video) - публичный URL storage;
    kind=video_link - сама ссылка; kind=gallery - items изображений.
    layout отдаётся у kind=image (раскладка изображения) и kind=gallery
    (вариант показа галереи); у блоков остальных kind поле остаётся
    UNSET - ключа нет в JSON.
    """
    kind = cast(
        'Literal["text", "image", "video", "video_link", "gallery"]',
        block.kind,
    )
    if kind == RecipeBlock.KIND_TEXT:
        return RecipeBlockOut(
            id=block.pk,
            kind=kind,
            order=block.order,
            text=block.text,
        )
    if kind == RecipeBlock.KIND_GALLERY:
        return RecipeBlockOut(
            id=block.pk,
            kind=kind,
            order=block.order,
            layout=block_layout_out(block, kind),
            items=[
                gallery_item_out(gallery_item, storage)
                for gallery_item in block.items.all()
            ],
        )
    payload_url = (
        (block.url or "")
        if kind == RecipeBlock.KIND_VIDEO_LINK
        else keys.public_url(storage, block.object_key or "")
    )
    return RecipeBlockOut(
        id=block.pk,
        kind=kind,
        order=block.order,
        url=payload_url,
        layout=block_layout_out(block, kind),
    )


def block_outs(
    recipe: Recipe,
    storage: ObjectStoragePort,
) -> list[RecipeBlockOut]:
    """Блоки контента рецепта в порядке (order, id)."""
    return [block_out(block, storage) for block in recipe.blocks.all()]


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
        image=keys.public_url(storage, recipe.image_key),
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
        blocks=block_outs(recipe, storage),
        is_favorited=is_favorited,
        is_in_shopping_cart=is_in_shopping_cart,
    )


def recipe_list_out(
    recipe: Recipe,
    *,
    viewer_id: int | None,
    storage: ObjectStoragePort,
) -> RecipeListOut:
    """RecipeListOut для списка: как recipe_out, но без blocks."""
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
        image=keys.public_url(storage, recipe.image_key),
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


def recipe_out_created(
    recipe: Recipe,
    *,
    author: User,
    tags: list[Tag],
    ingredients: list[tuple[Ingredient, int, uuid.UUID | None]],
    storage: ObjectStoragePort,
) -> RecipeOut:
    """RecipeOut сразу после создания - без лишних запросов.

    Строки состава сгруппированы по group (bulk_create сохранял
    порядок списка): первая строка группы - основная, остальные -
    alternatives. Блоки (уже сохранённые) читаются из БД - там
    расставлены pk и порядок.
    """
    rows_by_group: dict[uuid.UUID, list[tuple[Ingredient, int]]] = {}
    for ingredient, amount, group in ingredients:
        if group is not None:
            rows_by_group.setdefault(group, []).append((ingredient, amount))
    return RecipeOut(
        id=recipe.pk,
        name=recipe.name,
        image=keys.public_url(storage, recipe.image_key),
        text=recipe.text,
        cooking_time=recipe.cooking_time,
        tags=[tag_out(tag) for tag in tags],
        author=user_public(author, is_subscribed=False, storage=storage),
        ingredients=[
            _created_ingredient_out(
                ingredient,
                amount,
                group,
                rows_by_group,
            )
            for ingredient, amount, group in ingredients
            # группу отдаём одной строкой - только первичную по pk
            if group is None or rows_by_group[group][0][0].pk == ingredient.pk
        ],
        blocks=block_outs(recipe, storage),
        is_favorited=False,
        is_in_shopping_cart=False,
    )


def _created_ingredient_out(
    ingredient: Ingredient,
    amount: int,
    group: uuid.UUID | None,
    rows_by_group: Mapping[uuid.UUID, list[tuple[Ingredient, int]]],
) -> RecipeIngredientOut:
    """Строка состава созданного рецепта с alternatives своей группы."""
    alternatives = [
        RecipeIngredientAlternativeOut(
            id=row_ingredient.pk,
            name=row_ingredient.name,
            measurement_unit=row_ingredient.measurement_unit,
            amount=row_amount,
        )
        for row_ingredient, row_amount in (
            rows_by_group.get(group, []) if group is not None else []
        )
        if row_ingredient.pk != ingredient.pk
    ]
    return RecipeIngredientOut(
        id=ingredient.pk,
        name=ingredient.name,
        measurement_unit=ingredient.measurement_unit,
        amount=amount,
        alternatives=alternatives,
    )


def recipe_list_page(
    page_obj: DjangoPage[Recipe],
    *,
    viewer_id: int | None,
    storage: ObjectStoragePort,
) -> Paginated[RecipeListOut]:
    """Страница ленты: django-Page моделей -> Paginated[RecipeListOut]."""
    items = [
        recipe_list_out(item, viewer_id=viewer_id, storage=storage)
        for item in page_obj.object_list
    ]
    return Paginated(
        count=page_obj.paginator.count,
        num_pages=page_obj.paginator.num_pages,
        per_page=page_obj.paginator.per_page,
        page=Page(number=page_obj.number, object_list=items),
    )


def get_recipe_out(
    recipe_id: int,
    *,
    viewer_id: int | None,
    storage: ObjectStoragePort,
) -> RecipeOut:
    """Рецепт по id; отсутствует -> NotFound (404)."""
    recipe = recipe_queryset(viewer_id).filter(id=recipe_id).first()
    if recipe is None:
        raise NotFound("recipe not found")
    return recipe_out(recipe, viewer_id=viewer_id, storage=storage)
