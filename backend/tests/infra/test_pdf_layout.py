"""Раскладка PDF "Список покупок": разделы на разных листах, ссылки, шапка.

У fpdf2 нет извлечения текста, а pypdf в dev-зависимостях отсутствует,
поэтому текст по страницам записывает инструментированный подкласс
RecordingShoppingListPDF (сухие прогоны измерений не записываются);
кликабельные ссылки проверяются по аннотациям pdf.pages[n].annots.
"""

from typing import Any, Final

import pytest

from foodgram.infra.pdf.constants import FONT_FAMILY
from foodgram.infra.pdf.document import ShoppingListPDF
from foodgram.infra.pdf.fonts import REGULAR_CANDIDATES, find_font
from foodgram.infra.ports import (
    ShoppingListDocument,
    ShoppingListIngredient,
    ShoppingListRecipe,
)

pytestmark = pytest.mark.infra

BASE_URL: Final[str] = "https://pavel-foodgram.duckdns.org"
INGREDIENT_COUNT: Final[int] = 30  # сводка ингредиентов занимает два листа
TEXT_ARG_INDEX: Final[int] = 2  # text - третий позиционный аргумент cell
FIRST_RECIPES_PAGE: Final[int] = 2  # раздел "Рецепты" - не первый лист


class RecordingShoppingListPDF(ShoppingListPDF):
    """ShoppingListPDF, записывающий выводимый текст по страницам."""

    def __init__(self, bold: bool) -> None:
        super().__init__(bold)
        self.page_texts: dict[int, list[str]] = {}
        self._suspended = False  # истинно во время сухих прогонов

    def _record(self, text: str) -> None:
        if text and not self._suspended:
            self.page_texts.setdefault(self.page_no(), []).append(text)

    @staticmethod
    def _arg_text(args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
        """Текст вызова cell/multi_cell: kwarg text или 3-й аргумент."""
        if "text" in kwargs:
            text = kwargs["text"]
        elif len(args) > TEXT_ARG_INDEX:
            text = args[TEXT_ARG_INDEX]
        else:
            text = ""
        return str(text)

    def cell(self, *args: Any, **kwargs: Any) -> Any:
        self._record(self._arg_text(args, kwargs))
        return super().cell(*args, **kwargs)

    def multi_cell(self, *args: Any, **kwargs: Any) -> Any:
        if kwargs.get("dry_run"):
            self._suspended = True
            try:
                return super().multi_cell(*args, **kwargs)
            finally:
                self._suspended = False
        self._record(self._arg_text(args, kwargs))
        return super().multi_cell(*args, **kwargs)


def _sample_document() -> ShoppingListDocument:
    """Документ с листом ингредиентов на 2 страницы и тремя рецептами."""
    ingredients = tuple(
        ShoppingListIngredient(
            name=f"Ингредиент {index:02d}",
            unit="г",
            amount=100 + index,
        )
        for index in range(INGREDIENT_COUNT)
    )
    recipes = tuple(
        ShoppingListRecipe(
            name=name,
            author=author,
            cooking_time=cooking_time,
            public_url=f"{BASE_URL}/recipes/{pk}/",
        )
        for pk, (name, author, cooking_time) in enumerate(
            (
                ("Медовый торт", "anna", 40),
                ("Грибной суп", "bob", 15),
                ("Овсяная каша", "carol", 25),
            ),
            start=71,
        )
    )
    return ShoppingListDocument(
        owner_username="pavel",
        owner_email="pavel@example.com",
        ingredients=ingredients,
        recipes=recipes,
    )


def _build_pages(
    document: ShoppingListDocument,
) -> RecordingShoppingListPDF:
    """Собирает PDF с реальной Regular-гарнитурой проекта."""
    regular = find_font(REGULAR_CANDIDATES)
    assert regular is not None, "Regular-гарнитура — обязательный ресурс"
    pdf = RecordingShoppingListPDF(bold=False)
    pdf.add_font(FONT_FAMILY, style="", fname=str(regular))
    pdf.add_font(FONT_FAMILY, style="I", fname=str(regular))
    pdf.build(document)
    return pdf


def _page_text(pdf: RecordingShoppingListPDF, page: int) -> str:
    """Весь текст, выведенный на лист (строки через перевод строки)."""
    return "\n".join(pdf.page_texts.get(page, ()))


def _annotation_uris(pdf: ShoppingListPDF) -> list[str]:
    """URI всех ссылок-аннотаций документа по порядку страниц."""
    uris: list[str] = []
    for page_number in sorted(pdf.pages):
        for annot in pdf.pages[page_number].annots or []:
            uri = getattr(getattr(annot, "a", None), "uri", None)
            if isinstance(uri, str):
                uris.append(uri)
    return uris


def test_recipes_section_on_own_pages() -> None:
    """Названия рецептов не попадают на листы списка покупок."""
    pdf = _build_pages(_sample_document())
    assert pdf.page_no() >= FIRST_RECIPES_PAGE
    first_page = _page_text(pdf, 1)
    assert "Медовый торт" not in first_page
    assert "Грибной суп" not in first_page
    assert "Овсяная каша" not in first_page
    rest_pages = "\n".join(
        _page_text(pdf, page) for page in range(2, pdf.page_no() + 1)
    )
    assert "Медовый торт" in rest_pages
    assert "Грибной суп" in rest_pages
    assert "Овсяная каша" in rest_pages


def test_recipe_block_contains_name_author_url() -> None:
    """На листе "Рецепты" - название, автор и видимый URL первого.

    Строка автора - ровно "Автор: <имя>": время приготовления в блок
    не входит (пользователь перечислил состав блока без него).
    """
    pdf = _build_pages(_sample_document())
    recipes_page = min(
        page
        for page in range(1, pdf.page_no() + 1)
        if "Рецепты" in _page_text(pdf, page)
    )
    assert recipes_page > 1
    text = _page_text(pdf, recipes_page)
    assert "Медовый торт" in text
    assert "Автор: anna" in text
    assert "· 40 минут" not in text
    assert f"{BASE_URL}/recipes/71/" in text


def test_link_annotation_per_recipe() -> None:
    """На каждый рецепт - одна кликабельная ссылка с его URL."""
    pdf = _build_pages(_sample_document())
    assert _annotation_uris(pdf) == [
        f"{BASE_URL}/recipes/71/",
        f"{BASE_URL}/recipes/72/",
        f"{BASE_URL}/recipes/73/",
    ]


def test_section_header_on_every_page() -> None:
    """Шапка с названием раздела - на каждом листе; метаданные - на 1-м."""
    pdf = _build_pages(_sample_document())
    for page in range(1, pdf.page_no() + 1):
        text = _page_text(pdf, page)
        assert "Список покупок" in text or "Рецепты" in text
    assert "Список покупок" in _page_text(pdf, 1)
    assert "Рецепты" in _page_text(pdf, pdf.page_no())
    assert "для pavel (pavel@example.com)" in _page_text(pdf, 1)
    assert all(
        "для pavel" not in _page_text(pdf, page)
        for page in range(2, pdf.page_no() + 1)
    )


def test_single_recipe_still_gets_own_page() -> None:
    """Один рецепт - раздел "Рецепты" всё равно на отдельном листе."""
    document = ShoppingListDocument(
        owner_username="pavel",
        owner_email="",
        recipes=(
            ShoppingListRecipe(
                name="Грибной суп",
                author="bob",
                cooking_time=15,
                public_url=f"{BASE_URL}/recipes/9/",
            ),
        ),
    )
    pdf = _build_pages(document)
    assert pdf.page_no() == FIRST_RECIPES_PAGE
    assert "Грибной суп" not in _page_text(pdf, 1)
    assert "Грибной суп" in _page_text(pdf, FIRST_RECIPES_PAGE)


def test_recipe_without_url_has_no_links() -> None:
    """Рецепт без public_url: блок без ссылки и QR (дефолт поля)."""
    document = ShoppingListDocument(
        owner_username="pavel",
        owner_email="",
        recipes=(
            ShoppingListRecipe(
                name="Суп",
                author="bob",
                cooking_time=10,
            ),
        ),
    )
    pdf = _build_pages(document)
    assert pdf.page_no() == FIRST_RECIPES_PAGE
    assert not _annotation_uris(pdf)
    assert "Суп" in _page_text(pdf, FIRST_RECIPES_PAGE)


def test_empty_document_is_single_branded_page() -> None:
    """Пустая корзина: один лист "Список покупок", без раздела рецептов."""
    pdf = _build_pages(
        ShoppingListDocument(owner_username="pavel", owner_email="")
    )
    assert pdf.page_no() == 1
    text = _page_text(pdf, 1)
    assert "Список покупок пуст." in text
    assert "Рецепты" not in text
    assert _annotation_uris(pdf) == []


def test_ingredients_summary_lists_quantities() -> None:
    """Сводка ингредиентов остаётся на листах списка: имя и количество."""
    pdf = _build_pages(_sample_document())
    first_page = _page_text(pdf, 1)
    assert "Ингредиент 00" in first_page
    assert "100 г" in first_page
