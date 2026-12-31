"""Модульные тесты сервисного слоя RecipesService и PDF-рендерера."""

import re
import zlib
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Final

import pytest
from django.test import TestCase

from api.errors import DomainError, ImageKeyNotFound
from api.generated.actor import AuthActor
from api.generated.contracts import (
    DeleteRecipeCommand,
    UpdateRecipeCommand,
)
from foodgram.infra.di import resolve
from foodgram.infra.pdf import FpdfShoppingListRenderer
from foodgram.infra.ports import (
    IngredientAmount,
    ShoppingListDocument,
    ShoppingListIngredient,
    ShoppingListRecipe,
)
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from recipes.logic import RecipesService
from recipes.models import Recipe

pytestmark = pytest.mark.db

MAX_NAME_LEN: Final[int] = 100
INVALID_COOKING_TIME: Final[int] = 0
SAMPLE_AMOUNT: Final[int] = 250
BAD_REQUEST_STATUS: Final[int] = 400
MULTIPAGE_ITEM_COUNT: Final[int] = 105
MIN_MULTIPAGE_PAGES: Final[int] = 2
MIN_PDF_SIZE: Final[int] = 1024
BRAND_NAME: Final[str] = "Foodgram"
DOC_TITLE: Final[str] = "Список покупок"
RECIPES_TITLE: Final[str] = "Рецепты"
#: Образец с 1 рецептом: лист списка + отдельный лист "Рецепты".
SAMPLE_PDF_PAGES: Final[int] = 2
SITE_DOMAIN: Final[str] = "pavel-foodgram.duckdns.org"
OWNER_USERNAME: Final[str] = "pavel"
OWNER_EMAIL: Final[str] = "pavel@example.com"
PRIMARY_INGREDIENT: Final[str] = "Сливки"
PRIMARY_AMOUNT_TEXT: Final[str] = "200 мл"
ALTERNATIVE_TEXT: Final[str] = "или Сметана 200 г"
ALTERNATIVE_NAME: Final[str] = "Сметана"

_PDF_OBJ_RE = re.compile(rb"(\d+) 0 obj(.*?)endobj", re.S)
_PDF_STREAM_RE = re.compile(rb"stream\r?\n(.*?)endstream", re.S)
_PDF_IMAGE_MARKER: Final[bytes] = b"/Subtype /Image"
_CMAP_BFCHAR_RE = re.compile(rb"beginbfchar(.*?)endbfchar", re.S)
_CMAP_BFRANGE_RE = re.compile(rb"beginbfrange(.*?)endbfrange", re.S)
_CMAP_PAIR_RE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
_CMAP_TRIPLE_RE = re.compile(
    rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>"
)
_TEXT_TOKEN_RE = re.compile(
    rb"/(F\d+)\s+[\d.]+\s+Tf"
    rb"|\(((?:\\.|[^\\()])*)\)\s*Tj"
    rb"|\[((?:\\.|[^\]\\])*)\]\s*TJ"
    rb"|[qQ]|ET",
    re.S,
)
_STRING_RE = re.compile(rb"\(((?:\\.|[^\\()])*)\)", re.S)
_ESCAPE_MAP: Final[dict[int, int]] = {
    0x6E: 10,
    0x72: 13,
    0x74: 9,
    0x62: 8,
    0x66: 12,
}
_BACKSLASH: Final[int] = 0x5C
_OCTAL_MIN: Final[int] = 0x30
_OCTAL_MAX: Final[int] = 0x37
_OCTAL_DIGITS: Final[int] = 3
#: Ширина glyph ID в байтах (Identity-H кодирует их парами)
_GLYPH_WIDTH: Final[int] = 2


def _pdf_page_count(pdf_bytes: bytes) -> int:
    """Число страниц PDF: объекты /Type /Page (кроме /Type /Pages)."""
    return len(re.findall(rb"/Type\s*/Page(?!s)", pdf_bytes))


def _pdf_words(pdf_bytes: bytes) -> str:
    """Текст PDF одной строкой с нормализованными пробелами."""
    return " ".join(_pdf_text(pdf_bytes).split())


def _pdf_text(pdf_bytes: bytes) -> str:
    """Извлекает юникод-текст из PDF, снятого с fpdf2.

    fpdf2 пишет текст как 2-байтовые glyph ID (Identity-H) с картой
    ToUnicode; строки текста - литеральные PDF-строки с экранированием,
    каждая в q...Q-блоке (шрифт внутри блока может переключаться через
    Tf, а после Q восстанавливается стеком состояний).
    """
    objects = {
        int(match.group(1)): match.group(2)
        for match in _PDF_OBJ_RE.finditer(pdf_bytes)
    }
    fonts: dict[str, int] = {}
    font_block = re.search(rb"/Font\s*<<(.*?)>>", pdf_bytes, re.S)
    if font_block is not None:
        fonts.update(
            (name.decode(), int(num))
            for name, num in re.findall(
                rb"/(F\d+)\s+(\d+)\s+0\s+R", font_block.group(1)
            )
        )
    cmaps: dict[str, dict[int, str]] = {}
    for resource_name, font_number in fonts.items():
        to_unicode = re.search(
            rb"/ToUnicode\s+(\d+)\s+0\s+R", objects[font_number]
        )
        if to_unicode:
            cmap_data = _pdf_stream(objects[int(to_unicode.group(1))])
            if cmap_data is not None:
                cmaps[resource_name] = _parse_cmap(cmap_data)
    chunks: list[str] = []
    for body in objects.values():
        content = _pdf_stream(body)
        if content is None or b"BT" not in content:
            continue
        chunks.extend(_content_text(content, cmaps))
    return "".join(chunks)


def _pdf_stream(object_body: bytes) -> bytes | None:
    """Распаковывает поток объекта PDF (FlateDecode или без сжатия)."""
    match = _PDF_STREAM_RE.search(object_body)
    if match is None:
        return None
    chunk = match.group(1)
    dictionary = object_body.split(b"stream", 1)[0]
    return zlib.decompress(chunk) if b"FlateDecode" in dictionary else chunk


def _hex_to_unicode(hexstr: bytes) -> str:
    """UTF-16BE-последовательность из CMap -> символы."""
    return bytes.fromhex(hexstr.decode("ascii")).decode("utf-16-be", "replace")


def _parse_cmap(data: bytes) -> dict[int, str]:
    """Разбирает ToUnicode CMap: bfchar и bfrange -> glyph ID -> текст."""
    mapping: dict[int, str] = {}
    for section in _CMAP_BFCHAR_RE.findall(data):
        mapping.update(
            (int(src, 16), _hex_to_unicode(dst))
            for src, dst in _CMAP_PAIR_RE.findall(section)
        )
    for section in _CMAP_BFRANGE_RE.findall(data):
        for lo_hex, hi_hex, base_hex in _CMAP_TRIPLE_RE.findall(section):
            low, high, base_start = (
                int(value, 16) for value in (lo_hex, hi_hex, base_hex)
            )
            for code in range(low, high + 1):
                mapping[code] = chr(base_start + code - low)
        ranges = re.findall(
            rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]",
            section,
            re.S,
        )
        for lo, _hi, targets in ranges:
            for offset, dst in enumerate(_cmap_array_targets(targets)):
                mapping[int(lo, 16) + offset] = _hex_to_unicode(dst)
    return mapping


def _cmap_array_targets(section: bytes) -> list[bytes]:
    """Список целей <...> в массиве bfrange."""
    return re.findall(rb"<([0-9A-Fa-f]+)>", section)


def _parse_pdf_string(raw: bytes) -> bytes:
    r"""Разэкранирует литеральную PDF-строку (\\, \(, \), \ddd)."""
    out = bytearray()
    idx = 0
    while idx < len(raw):
        char = raw[idx]
        if char != _BACKSLASH:
            out.append(char)
            idx += 1
            continue
        nxt = raw[idx + 1]
        if nxt in _ESCAPE_MAP:
            out.append(_ESCAPE_MAP[nxt])
            idx += 2
        elif nxt in b"()\\" or not _OCTAL_MIN <= nxt <= _OCTAL_MAX:
            out.append(nxt)
            idx += 2
        else:
            digits = bytearray()
            pos = idx + 1
            while (
                pos < len(raw)
                and len(digits) < _OCTAL_DIGITS
                and _OCTAL_MIN <= raw[pos] <= _OCTAL_MAX
            ):
                digits.append(raw[pos])
                pos += 1
            out.append(int(digits.decode("ascii"), 8))
            idx = pos
    return bytes(out)


def _glyphs_to_text(glyph_bytes: bytes, cmap: Mapping[int, str]) -> str:
    """2-байтовые glyph ID (Identity-H) -> unicode по карте шрифта."""
    even_length = len(glyph_bytes) - len(glyph_bytes) % 2
    return "".join(
        cmap.get(int.from_bytes(glyph_bytes[start:stop], "big"), "")
        for start, stop in zip(
            range(0, even_length, _GLYPH_WIDTH),
            range(_GLYPH_WIDTH, even_length + 1, _GLYPH_WIDTH),
            strict=True,
        )
    )


def _content_text(
    content: bytes,
    cmaps: dict[str, dict[int, str]],
) -> list[str]:
    """Текстовые фрагменты потока страницы с учётом стека q/Q."""
    chunks: list[str] = []
    current: dict[int, str] = {}
    font_stack: list[dict[int, str]] = []
    for token in _TEXT_TOKEN_RE.finditer(content):
        font_number = token.group(1)
        if font_number is not None:
            current = cmaps.get(font_number.decode(), {})
        elif token.group(2) is not None:
            chunks.append(
                _glyphs_to_text(_parse_pdf_string(token.group(2)), current)
            )
        elif token.group(3) is not None:
            chunks.extend(
                _glyphs_to_text(_parse_pdf_string(literal), current)
                for literal in _STRING_RE.findall(token.group(3))
            )
        elif token.group(0) == b"q":
            font_stack.append(current)
        elif token.group(0) == b"Q" and font_stack:
            current = font_stack.pop()
        else:
            chunks.append("\n")
    return chunks


def _sample_document() -> ShoppingListDocument:
    """Документ "Список покупок": 2 позиции, 1 рецепт, альтернатива."""
    return ShoppingListDocument(
        owner_username=OWNER_USERNAME,
        owner_email=OWNER_EMAIL,
        ingredients=(
            ShoppingListIngredient(
                name=PRIMARY_INGREDIENT,
                unit="мл",
                amount=200,
                alternatives=(
                    IngredientAmount(
                        name=ALTERNATIVE_NAME, unit="г", amount=200
                    ),
                ),
            ),
            ShoppingListIngredient(
                name="Мука пшеничная",
                unit="г",
                amount=SAMPLE_AMOUNT,
            ),
        ),
        recipes=(
            ShoppingListRecipe(
                name="Блины",
                author=OWNER_USERNAME,
                cooking_time=40,
                ingredients=(
                    IngredientAmount(
                        name="Мука пшеничная",
                        unit="г",
                        amount=SAMPLE_AMOUNT,
                    ),
                ),
            ),
        ),
    )


def _actor_for(user: User) -> AuthActor:
    return AuthActor(
        user_id=user.pk,
        token_key="test-token",
        viewer_id=user.pk,
    )


@pytest.fixture
def recipes_service() -> RecipesService:
    """Резолвит RecipesService из тестового DI-контейнера."""
    return resolve(RecipesService)


@pytest.mark.parametrize(
    "command",
    (
        UpdateRecipeCommand(recipe_id=1, name=""),
        UpdateRecipeCommand(recipe_id=1, name="x" * (MAX_NAME_LEN + 1)),
        UpdateRecipeCommand(recipe_id=1, blocks=[]),
        UpdateRecipeCommand(recipe_id=1, cooking_time=INVALID_COOKING_TIME),
        UpdateRecipeCommand(recipe_id=1, tags=[]),
        UpdateRecipeCommand(recipe_id=1, ingredients=[]),
        UpdateRecipeCommand(recipe_id=1, image_key="recipes/1/not-a-uuid.png"),
    ),
)
def test_update_recipe_rejects_invalid_patch_fields(
    recipes_service: RecipesService,
    user: User,
    recipe: Recipe,
    command: UpdateRecipeCommand,
) -> None:
    """Невалидные поля в PATCH отклоняются с 400 до открытия транзакции."""
    patched = UpdateRecipeCommand(
        recipe_id=recipe.pk,
        name=command.name,
        image_key=command.image_key,
        tags=command.tags,
        cooking_time=command.cooking_time,
        blocks=command.blocks,
        ingredients=command.ingredients,
    )

    with pytest.raises(DomainError) as exc_info:
        recipes_service.update_recipe(actor=_actor_for(user), command=patched)

    assert exc_info.value.status == BAD_REQUEST_STATUS


def test_update_recipe_missing_new_image_key_raises(
    recipes_service: RecipesService,
    user: User,
    recipe: Recipe,
) -> None:
    """Если нового image_key нет в storage -> ImageKeyNotFound."""
    missing_key = f"recipes/{user.pk}/11111111-1111-1111-1111-111111111111.png"

    with pytest.raises(ImageKeyNotFound):
        recipes_service.update_recipe(
            actor=_actor_for(user),
            command=UpdateRecipeCommand(
                recipe_id=recipe.pk,
                image_key=missing_key,
            ),
        )


def test_update_recipe_deletes_old_image_on_commit(
    recipes_service: RecipesService,
    storage: InMemoryStorage,
    user: User,
    recipe: Recipe,
) -> None:
    """При замене картинки старый image_key удаляется после коммита."""
    old_key = recipe.image_key
    storage.put(key=old_key, content=b"old", content_type="image/png")
    new_key = f"recipes/{user.pk}/22222222-2222-2222-2222-222222222222.png"
    storage.put(key=new_key, content=b"new", content_type="image/png")

    with TestCase.captureOnCommitCallbacks(execute=True):
        recipes_service.update_recipe(
            actor=_actor_for(user),
            command=UpdateRecipeCommand(
                recipe_id=recipe.pk,
                image_key=new_key,
            ),
        )

    assert storage.head_object(key=old_key) is None
    assert storage.head_object(key=new_key) is not None


def test_delete_recipe_removes_image_on_commit(
    recipes_service: RecipesService,
    storage: InMemoryStorage,
    user: User,
    recipe: Recipe,
) -> None:
    """Удаление рецепта чистит его объект в storage после коммита."""
    key = recipe.image_key
    storage.put(key=key, content=b"img", content_type="image/png")

    with TestCase.captureOnCommitCallbacks(execute=True):
        recipes_service.delete_recipe(
            actor=_actor_for(user),
            command=DeleteRecipeCommand(recipe_id=recipe.pk),
        )

    assert storage.head_object(key=key) is None


def test_fpdf_renderer_cyrillic_and_missing_font(tmp_path: Path) -> None:
    """Рендерер собирает PDF с кириллицей и падает без файла шрифта."""
    document = ShoppingListDocument(
        owner_username=OWNER_USERNAME,
        owner_email=OWNER_EMAIL,
        ingredients=(
            ShoppingListIngredient(
                name="Мука пшеничная",
                unit="г",
                amount=SAMPLE_AMOUNT,
            ),
        ),
    )
    pdf_bytes = FpdfShoppingListRenderer().render(document)
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes
    assert len(pdf_bytes) > MIN_PDF_SIZE
    assert "Мука пшеничная" in _pdf_words(pdf_bytes)

    with pytest.raises(FileNotFoundError):
        FpdfShoppingListRenderer(font_path=tmp_path / "missing.otf")


def test_fpdf_renderer_branded_header_and_footer() -> None:
    """Шапка с лого-вордмарком, метаданные и футер с нумерацией страниц.

    Раздел "Рецепты" живёт на своём листе: документ из образца -
    2 страницы (лист списка + лист рецептов), футер нумерует обе.
    """
    pdf_bytes = FpdfShoppingListRenderer().render(_sample_document())
    words = _pdf_words(pdf_bytes)
    assert _PDF_IMAGE_MARKER in pdf_bytes  # лого - растровый XObject
    assert DOC_TITLE in words
    assert RECIPES_TITLE in words
    assert f"{date.today():%d.%m.%Y}" in words
    assert f"для {OWNER_USERNAME} ({OWNER_EMAIL})" in words
    assert SITE_DOMAIN in words
    assert _pdf_page_count(pdf_bytes) == SAMPLE_PDF_PAGES
    assert (
        f"Сгенерировано {BRAND_NAME} · страница 1 из {SAMPLE_PDF_PAGES}"
        in words
    )
    assert (
        f"Сгенерировано {BRAND_NAME} · страница "
        f"{SAMPLE_PDF_PAGES} из {SAMPLE_PDF_PAGES}"
    ) in words


def test_fpdf_renderer_summary_plate_counts() -> None:
    """Плашка итогов: число позиций и рецептов списка."""
    pdf_bytes = FpdfShoppingListRenderer().render(_sample_document())
    assert "2 позиции · 1 рецепт" in _pdf_words(pdf_bytes)


def test_fpdf_renderer_shows_alternatives_after_or() -> None:
    """Взаимозаменяемые ингредиенты - после "или", без своей строки."""
    document = ShoppingListDocument(
        owner_username=OWNER_USERNAME,
        owner_email=OWNER_EMAIL,
        ingredients=(
            ShoppingListIngredient(
                name=PRIMARY_INGREDIENT,
                unit="мл",
                amount=200,
                alternatives=(
                    IngredientAmount(
                        name=ALTERNATIVE_NAME, unit="г", amount=200
                    ),
                ),
            ),
        ),
    )
    pdf_bytes = FpdfShoppingListRenderer().render(document)
    words = _pdf_words(pdf_bytes)
    assert (
        f"{PRIMARY_INGREDIENT} {PRIMARY_AMOUNT_TEXT} {ALTERNATIVE_TEXT}"
        in words
    )
    assert words.count(ALTERNATIVE_TEXT) == 1
    assert words.count(ALTERNATIVE_NAME) == 1


def test_fpdf_renderer_empty_list_is_valid_pdf() -> None:
    """Пустой список покупок тоже даёт валидный одностраничный PDF."""
    document = ShoppingListDocument(
        owner_username=OWNER_USERNAME,
        owner_email=OWNER_EMAIL,
    )
    pdf_bytes = FpdfShoppingListRenderer().render(document)
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes
    assert _pdf_page_count(pdf_bytes) == 1
    assert "Список покупок пуст" in _pdf_words(pdf_bytes)
    assert BRAND_NAME in _pdf_words(pdf_bytes)


def test_fpdf_renderer_multipage_beyond_100_items() -> None:
    """100+ позиций растягивают документ на несколько страниц.

    Футер каждой страницы содержит домен и номер с общим числом
    страниц (alias {nb}).
    """
    document = ShoppingListDocument(
        owner_username=OWNER_USERNAME,
        owner_email=OWNER_EMAIL,
        ingredients=tuple(
            ShoppingListIngredient(
                name=f"Ингредиент №{index}",
                unit="г",
                amount=index * SAMPLE_AMOUNT,
            )
            for index in range(1, MULTIPAGE_ITEM_COUNT + 1)
        ),
    )
    pdf_bytes = FpdfShoppingListRenderer().render(document)
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes
    assert len(pdf_bytes) > MIN_PDF_SIZE
    pages = _pdf_page_count(pdf_bytes)
    assert pages >= MIN_MULTIPAGE_PAGES
    words = _pdf_words(pdf_bytes)
    assert f"страница 1 из {pages}" in words
    assert f"страница {pages} из {pages}" in words
    assert SITE_DOMAIN in words
