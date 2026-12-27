"""Чистые правила обработки AVIF: ключи, content-type, размеры, блокировка.

Единственный источник решений "конвертировать или пропустить", который
можно проверить юнит-тестами без storage, Pillow и БД. Целевой ключ -
тот же путь/стем с суффиксом ``.avif``: URL объекта меняет только
расширение, префиксы пользователей не затрагиваются.
"""

AVIF_SUFFIX = ".avif"

#: Content-Type результата конвертации (put_object и в спецификации).
AVIF_CONTENT_TYPE = "image/avif"

#: Что конвертируем: статические изображения (content-type из HeadObject).
#: Анимированный GIF, image/avif (уже конвертирован) и видео - выход.
CONVERTIBLE_CONTENT_TYPES: frozenset[str] = frozenset(
    {"image/jpeg", "image/png", "image/webp", "image/gif"},
)

#: Префикс Redis-блокировки от параллельных дубликатов задачи.
LOCK_PREFIX = "media:avif:"


def is_avif_key(key: str) -> bool:
    """Ключ уже ссылается на сконвертированный объект?"""
    return key.lower().endswith(AVIF_SUFFIX)


def avif_target_key(key: str) -> str:
    """Целевой ключ: тот же путь/стем, расширение -> ``.avif``.

    Ключ без расширения (бывает только в редких ручных правках БД)
    получает ``.avif`` как суффикс: путь не теряется.
    """
    stem, dot, extension = key.rpartition(".")
    if not dot or "/" in extension:
        return f"{key}{AVIF_SUFFIX}"
    return f"{stem}{AVIF_SUFFIX}"


def convertible_content_type(content_type: str | None) -> bool:
    """Content-Type оригинала допускает AVIF-конвертацию?"""
    if content_type is None:
        return False
    return content_type.lower() in CONVERTIBLE_CONTENT_TYPES


def resized_dimensions(
    width: int,
    height: int,
    *,
    max_edge: int,
) -> tuple[int, int]:
    """Размеры после сжатия: длинная сторона <= max_edge, пропорция та же.

    Меньше порога - размеры не меняются (увеличивать нельзя никогда);
    больше - целочисленная пропорция (длинная сторона ровно max_edge).
    """
    long_edge = max(width, height)
    if long_edge <= max_edge:
        return (width, height)
    return (
        max(1, width * max_edge // long_edge),
        max(1, height * max_edge // long_edge),
    )


def smaller_result(original_size: int, encoded_size: int) -> bool:
    """Результат кодирования МЕНЬШЕ оригинала (замена оправдана)?

    Равные размеры - не замена: перезапись ради одинакового веса смысла
    не имеет.
    """
    return encoded_size < original_size


def lock_key(key: str) -> str:
    """Ключ Redis-блокировки конвертации (см. media.infra.locks)."""
    return f"{LOCK_PREFIX}{key}"
