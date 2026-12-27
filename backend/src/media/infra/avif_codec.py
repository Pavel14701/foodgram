"""Pillow-обвязка обработки AVIF: декодирование, подготовка, кодирование.

Единственное место, знающее Pillow (libavif идёт в бинарном wheel'е
Pillow - сборки из исходников и системного avifenc не требуется).
Подготовка оригинала: EXIF-поворот (ImageOps.exif_transpose), запрет
анимации, нормализация режима (альфа сохраняется, CMYK -> RGB), сжатие
по длинной стороне (LANCZOS, без увеличения) - правила домена
(media.domain.avif), механика пикселей - здесь.
"""

import io
from typing import Final

from PIL import Image, ImageOps

from media.domain.avif import resized_dimensions

#: Режимы Pillow, кодируемые в AVIF без преобразования.
_KEEP_MODES: Final[frozenset[str]] = frozenset({"RGB", "RGBA", "L"})


class AnimatedImageSkip(Exception):
    """Изображение анимировано - AVIF-конвертация не выполняется."""


def load_static_image(body: bytes) -> Image.Image:
    """Декодирует оригинал и готовит к кодированию.

    Анимация -> AnimatedImageSkip; битые байты -> UnidentifiedImageError
    (обе ситуации - перманентный отказ, в задачах не ретраятся).
    exif_transpose применяет поворот из EXIF; режим нормализуется:
    RGBA/L (альфа и оттенки серого) сохраняются, LA и P с прозрачностью
    -> RGBA, CMYK и прочие экзотические -> RGB.
    """
    source = Image.open(io.BytesIO(body))
    if getattr(source, "is_animated", False):
        raise AnimatedImageSkip
    transposed = ImageOps.exif_transpose(source)
    image = source if transposed is None else transposed
    return _normalize_mode(image)


def fit_within(image: Image.Image, *, max_edge: int) -> Image.Image:
    """Сжимает по длинной стороне до max_edge (LANCZOS); не увеличивает."""
    width, height = image.size
    target = resized_dimensions(width, height, max_edge=max_edge)
    if target == (width, height):
        return image
    return image.resize(target, Image.Resampling.LANCZOS)


def encode_avif(image: Image.Image, *, quality: int, speed: int) -> bytes:
    """Кодирует изображение в AVIF (quality/speed - параметры libavif)."""
    buffer = io.BytesIO()
    image.save(buffer, format="AVIF", quality=quality, speed=speed)
    return buffer.getvalue()


def _normalize_mode(image: Image.Image) -> Image.Image:  # noqa: PLR0911
    """Режим, допустимый для AVIF-кодировщика (альфа не теряется)."""
    if image.mode in _KEEP_MODES:
        return image
    if image.mode in ("LA", "PA"):
        return image.convert("RGBA")
    if image.mode == "P":
        if "transparency" in image.info:
            return image.convert("RGBA")
        return image.convert("RGB")
    if image.mode == "CMYK":
        return image.convert("RGB")
    if image.mode == "1":
        return image.convert("L")
    return image.convert("RGB")
