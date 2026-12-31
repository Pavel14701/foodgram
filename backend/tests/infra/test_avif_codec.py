"""Pillow-кодировщик AVIF: декодирование, подготовка, кодирование.

Синтетические изображения генерируются Pillow'ом на месте - бинарных
фикстур нет. Сигнатура AVIF - байты 4..11 "ftypavif" (ISO-BMFF ftyp-бокс).
"""

import io

import pytest
from PIL import Image

from media.infra.avif_codec import (
    AnimatedImageSkip,
    encode_avif,
    fit_within,
    load_static_image,
)

pytestmark = pytest.mark.infra

FULLY_OPAQUE = 255
#: Кадр GIF и цвета двух кадров в тесте анимации
GIF_FRAME_EDGE = 16
GIF_FIRST_COLOR = (255, 0, 0)
GIF_SECOND_COLOR = (0, 0, 255)


def _jpeg_bytes(image: Image.Image, **save_kwargs: object) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", **save_kwargs)
    return buffer.getvalue()


def _noise_rgb(width: int, height: int) -> Image.Image:
    """Плотное "изображение" (шумовой градиент) - для честного кодирования."""
    image = Image.new("RGB", (width, height))
    for row in range(height):
        for column in range(width):
            image.putpixel(
                (column, row),
                (
                    (column * 7) % 256,
                    (row * 11) % 256,
                    (column + row) % 256,
                ),
            )
    return image


def test_jpeg_encodes_to_avif_signature() -> None:
    """JPEG -> AVIF: reopen знает формат, сигнатура ftypavif в байтах 4-11."""
    original = _jpeg_bytes(_noise_rgb(120, 80))
    image = load_static_image(original)
    encoded = encode_avif(image, quality=60, speed=6)

    assert encoded[4:12] == b"ftypavif"
    reopened = Image.open(io.BytesIO(encoded))
    assert reopened.format == "AVIF"
    assert reopened.size == (120, 80)


def test_exif_orientation_applied() -> None:
    """EXIF-поворот применяется: размеры меняются местами (orientation 6)."""
    exif = Image.Exif()
    exif[274] = 6  # orientation: повернуть на 270° CW
    original = _jpeg_bytes(_noise_rgb(40, 20), exif=exif)

    prepared = load_static_image(original)

    assert prepared.size == (20, 40)


def test_no_exif_dimensions_unchanged() -> None:
    """Без EXIF-поворота - размеры как у оригинала."""
    prepared = load_static_image(_jpeg_bytes(_noise_rgb(40, 20)))
    assert prepared.size == (40, 20)


def test_animated_gif_skipped() -> None:
    """Анимированный GIF (два кадра) - AnimatedImageSkip, не AVIF."""
    first = Image.new("RGB", (GIF_FRAME_EDGE, GIF_FRAME_EDGE), GIF_FIRST_COLOR)
    second = Image.new(
        "RGB", (GIF_FRAME_EDGE, GIF_FRAME_EDGE), GIF_SECOND_COLOR
    )
    buffer = io.BytesIO()
    first.save(
        buffer,
        format="GIF",
        save_all=True,
        append_images=(second,),
    )

    with pytest.raises(AnimatedImageSkip):
        load_static_image(buffer.getvalue())


def test_static_gif_converted() -> None:
    """Однокадровый GIF - конвертируемый (is_animated=False)."""
    buffer = io.BytesIO()
    Image.new("RGB", (16, 16), (0, 255, 0)).convert("P").save(
        buffer,
        format="GIF",
    )

    prepared = load_static_image(buffer.getvalue())
    assert prepared.mode == "RGB"
    assert encode_avif(prepared, quality=60, speed=6)[4:12] == b"ftypavif"


def test_alpha_preserved_rgba() -> None:
    """RGBA с прозрачным пикселем: альфа проходит в AVIF."""
    image = Image.new("RGBA", (16, 16), (0, 255, 0, 255))
    image.putpixel((0, 0), (0, 255, 0, 0))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    png = buffer.getvalue()

    encoded = encode_avif(load_static_image(png), quality=60, speed=6)
    reopened = Image.open(io.BytesIO(encoded))

    assert reopened.mode == "RGBA"
    transparent = reopened.getpixel((0, 0))
    opaque = reopened.getpixel((15, 15))
    assert isinstance(transparent, tuple) and isinstance(opaque, tuple)
    assert transparent[3] == 0
    assert opaque[3] == FULLY_OPAQUE


def test_palette_with_transparency_becomes_rgba() -> None:
    """P-режим с прозрачностью -> RGBA (альфа не теряется)."""
    image = Image.new("RGBA", (8, 8), (0, 0, 255, 255))
    image.putpixel((0, 0), (0, 0, 255, 0))
    buffer = io.BytesIO()
    image.quantize().save(buffer, format="PNG")
    assert Image.open(buffer).mode == "P"

    prepared = load_static_image(buffer.getvalue())

    assert prepared.mode == "RGBA"
    corner = prepared.getpixel((0, 0))
    assert isinstance(corner, tuple)
    assert corner[3] == 0


def test_palette_without_transparency_becomes_rgb() -> None:
    """P-режим без прозрачности -> RGB (лишняя альфа не нужна)."""
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (255, 0, 0)).quantize().save(buffer, format="PNG")

    prepared = load_static_image(buffer.getvalue())

    assert prepared.mode == "RGB"


def test_cmyk_becomes_rgb() -> None:
    """CMYK (JPEG-путь печати) -> RGB."""
    buffer = io.BytesIO()
    Image.new("CMYK", (16, 16), (10, 20, 30, 40)).save(buffer, format="JPEG")
    assert Image.open(buffer).mode == "CMYK"

    prepared = load_static_image(buffer.getvalue())

    assert prepared.mode == "RGB"


def test_grayscale_stays_grayscale() -> None:
    """L (оттенки серого) сохраняется: перекрашивать незачем."""
    buffer = io.BytesIO()
    Image.new("L", (16, 16), 128).save(buffer, format="PNG")

    assert load_static_image(buffer.getvalue()).mode == "L"


def test_fit_within_downscales_long_edge() -> None:
    """Длинная сторона ужимается до порога пропорционально (LANCZOS)."""
    image = _noise_rgb(3000, 1000)

    fitted = fit_within(image, max_edge=2400)

    assert fitted.size == (2400, 800)


def test_fit_within_never_upscales() -> None:
    """Меньше порога - тот же объект (без ресайза и без апскейла)."""
    image = _noise_rgb(100, 50)

    assert fit_within(image, max_edge=2400) is image
