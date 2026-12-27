"""Чистые правила обработки AVIF: ключи, content-type, размеры, вес."""

import pytest

from media.domain.avif import (
    CONVERTIBLE_CONTENT_TYPES,
    avif_target_key,
    convertible_content_type,
    is_avif_key,
    lock_key,
    resized_dimensions,
    smaller_result,
)

pytestmark = pytest.mark.unit


def test_target_key_replaces_extension_keeps_path() -> None:
    """Целевой ключ: тот же путь/стем, расширение -> .avif."""
    assert (
        avif_target_key("recipes/42/1f9d66cd-2a3b.jpg")
        == "recipes/42/1f9d66cd-2a3b.avif"
    )
    assert (
        avif_target_key("avatars/7/0a1b2c3d.webp") == "avatars/7/0a1b2c3d.avif"
    )


def test_target_key_without_extension_appends_suffix() -> None:
    """Ключ без расширения получает .avif суффиксом (путь не теряется)."""
    assert avif_target_key("recipes/42/1f9d66cd") == "recipes/42/1f9d66cd.avif"


def test_target_key_dot_in_directory_is_not_extension() -> None:
    """Точка в каталоге - не расширение файла: суффикс в конец."""
    assert avif_target_key("recipes/v1.2/file") == "recipes/v1.2/file.avif"


def test_is_avif_key_checks_suffix() -> None:
    """Уже сконвертированный ключ узнаётся по суффиксу."""
    assert is_avif_key("recipes/1/a.avif")
    assert is_avif_key("recipes/1/A.AVIF")
    assert not is_avif_key("recipes/1/a.jpg")
    assert not is_avif_key("recipes/1/avif")


def test_convertible_content_types_are_static_images() -> None:
    """Конвертируем jpeg/png/webp/статический gif; avif/видео/пустота - нет."""
    assert (
        frozenset(
            {"image/jpeg", "image/png", "image/webp", "image/gif"},
        )
        == CONVERTIBLE_CONTENT_TYPES
    )
    assert convertible_content_type("image/jpeg")
    assert convertible_content_type("IMAGE/PNG")
    assert convertible_content_type("image/webp")
    assert convertible_content_type("image/gif")
    assert not convertible_content_type("image/avif")
    assert not convertible_content_type("video/mp4")
    assert not convertible_content_type("application/octet-stream")
    assert not convertible_content_type(None)


def test_resized_dimensions_never_upscale() -> None:
    """Меньше порога - размеры не меняются (увеличивать нельзя)."""
    assert resized_dimensions(100, 50, max_edge=2400) == (100, 50)
    assert resized_dimensions(2400, 1600, max_edge=2400) == (2400, 1600)


def test_resized_dimensions_proportional_downscale() -> None:
    """Длинная сторона ужимается ровно до порога, пропорция та же."""
    assert resized_dimensions(4800, 1600, max_edge=2400) == (2400, 800)
    assert resized_dimensions(1600, 4800, max_edge=2400) == (800, 2400)
    assert resized_dimensions(3001, 2, max_edge=2400) == (2400, 1)


def test_smaller_result_strictly_smaller() -> None:
    """Замена только при СТРОГО меньшем весе (равный - не замена)."""
    assert smaller_result(original_size=1000, encoded_size=999)
    assert not smaller_result(original_size=1000, encoded_size=1000)
    assert not smaller_result(original_size=1000, encoded_size=1001)


def test_lock_key_namespaces_conversion() -> None:
    """Ключ Redis-блокировки - media:avif:{key}."""
    assert lock_key("recipes/1/a.jpg") == "media:avif:recipes/1/a.jpg"
