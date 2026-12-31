"""Блоки контента: чистые правила kind/layout и превью Recipe.text.

Домен recipes: без БД, storage и HTTP. Здесь единый источник констант
kind ("text"/"image"/...) и вариантов показа (LAYOUTS_BY_KIND) - модель
recipes.models.RecipeBlock импортирует их для choices, API-валидация и
сид используют те же значения через этот модуль. Правила:

- превью Recipe.text - соединение текстов text-блоков (join_preview -
  общее с сидом, foodgram.seeding.recipes);
- layout image- и gallery-блоков валидируют resolve_layout (API: чужой
  набор -> 400) и normalize_layout (сид: чужое значение молча даёт
  "normal"); у kind без вариантов показа хранится "normal".

Структурный тип PreparedBlockView описывает prepared-пару "блок +
строки галереи" (её строит services.blocks.resolve_blocks) без импорта
моделей и сервисов: домену нужны только читаемые атрибуты block.kind и
block.text.
"""

from collections.abc import Iterable
from http import HTTPStatus
from typing import Final, Protocol

from api.errors import DomainError

# --- kind блока (единый источник; модель импортирует для choices) -----

KIND_TEXT: Final[str] = "text"
KIND_IMAGE: Final[str] = "image"
KIND_VIDEO: Final[str] = "video"
KIND_VIDEO_LINK: Final[str] = "video_link"
KIND_GALLERY: Final[str] = "gallery"

# --- варианты показа (layout) -------------------------------------------

LAYOUT_NORMAL: Final[str] = "normal"
LAYOUT_WIDE: Final[str] = "wide"
LAYOUT_FLOAT_LEFT: Final[str] = "float_left"
LAYOUT_FLOAT_RIGHT: Final[str] = "float_right"
LAYOUT_STRIP: Final[str] = "strip"
LAYOUT_CAROUSEL: Final[str] = "carousel"
LAYOUT_COLLAGE: Final[str] = "collage"

#: Варианты показа image-блока (контракт RecipeBlockInput.layout).
IMAGE_LAYOUTS: Final[frozenset[str]] = frozenset(
    (
        LAYOUT_NORMAL,
        LAYOUT_WIDE,
        LAYOUT_FLOAT_LEFT,
        LAYOUT_FLOAT_RIGHT,
    ),
)
#: Варианты показа gallery-блока.
GALLERY_LAYOUTS: Final[frozenset[str]] = frozenset(
    (
        LAYOUT_NORMAL,
        LAYOUT_STRIP,
        LAYOUT_CAROUSEL,
        LAYOUT_COLLAGE,
    ),
)
#: Допустимые layout'ы по kind; у остальных kind вариантов нет.
LAYOUTS_BY_KIND: Final[dict[str, frozenset[str]]] = {
    KIND_IMAGE: IMAGE_LAYOUTS,
    KIND_GALLERY: GALLERY_LAYOUTS,
}


class _TextBlockView(Protocol):
    """Блок с читаемыми kind и markdown-текстом (модель или prepared).

    Поля объявлены ``object``: без django-плагина pyright видит у
    модели дескрипторы полей (TextField/CharField), а не str; рантайм
    значения приводятся к str в preview_text.
    """

    @property
    def text(self) -> object:
        """Текст блока (приводится к str в preview_text)."""
        ...

    @property
    def kind(self) -> object:
        """Тип блока (kind)."""
        ...


class PreparedBlockView(Protocol):
    """Структурный просмотр PreparedBlock (см. recipes.services.blocks)."""

    @property
    def block(self) -> _TextBlockView:
        """Блок prepared-рецепта."""
        ...


def join_preview(texts: Iterable[str]) -> str:
    r"""Соединяет тексты text-блоков в превью Recipe.text ("\\n\\n").

    Единственное место конкатенации: API (preview_text) и сид
    (foodgram.seeding.recipes.recipe_preview_text) не должны
    расходиться в разделителе. Пустые строки - как есть: сид сохраняет
    разделители для пустых текстов recipes.json (поведение тестами
    прибито), в API пустых текстов не бывает.
    """
    return "\n\n".join(texts)


def preview_text(prepared_blocks: Iterable[PreparedBlockView]) -> str:
    """Превью: тексты text-блоков через пустую строку.

    Участвует в поиске/карточках как раньше; пустые тексты (их не бывает:
    text-блок требует непустой текст) не пропускают лишние разделители.
    """
    return join_preview(
        str(prepared.block.text)
        for prepared in prepared_blocks
        if prepared.block.kind == KIND_TEXT
    )


def normalize_layout(value: object, kind: str) -> str:
    """Layout блока для СИДА; чужое/неизвестное значение -> "normal" МОЛЧА.

    Единый фолбэк сида (опечатка в recipes.json не должна ронять сид):
    для kind с вариантами показа (image/gallery) значение из чужого
    набора молча заменяется дефолтом, для остальных kind всегда
    "normal". API использует строгий resolve_layout.
    """
    allowed = LAYOUTS_BY_KIND.get(kind)
    if allowed is None:
        return LAYOUT_NORMAL
    layout = str(value or "")
    return layout if layout in allowed else LAYOUT_NORMAL


def resolve_layout(value: object, kind: str) -> str:
    """Layout блока для API; чужой набор -> 400 (ErrorDetail.loc = ["layout"]).

    UNSET/пустое значение -> дефолт "normal". kind=image принимают
    IMAGE_LAYOUTS, kind=gallery - GALLERY_LAYOUTS; значение из чужого
    набора (например, wide для gallery или carousel для image) -> 400.
    У kind без вариантов показа (text/video/video_link) layout
    игнорируется - хранится "normal".
    """
    layout = str(value or "")
    if not layout:
        return LAYOUT_NORMAL
    allowed = LAYOUTS_BY_KIND.get(kind)
    if allowed is None:
        return LAYOUT_NORMAL
    if layout in allowed:
        return layout
    raise DomainError(
        f"layout {layout!r} is not applicable to kind={kind}",
        loc=("layout",),
        status=HTTPStatus.BAD_REQUEST,
    )
