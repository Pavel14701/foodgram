"""QR-коды PDF "Список покупок": матрица segno и геометрия модуля."""

from typing import Final

import pytest

from foodgram.infra.pdf.constants import QR_QUIET_ZONE, QR_SIZE
from foodgram.infra.pdf.qrcode import module_size, qr_matrix

pytestmark = pytest.mark.infra

SAMPLE_URL: Final[str] = "https://pavel-foodgram.duckdns.org/recipes/71/"
#: QR версии 4 (как у URL образца): 33 модуля по стороне.
V4_MODULES: Final[int] = 33
DARK_MODULES_MIN: Final[int] = 300
DARK_MODULES_MAX: Final[int] = 800


def test_qr_matrix_size_and_dark_modules() -> None:
    """URL из образца -> QR версии 4: 33 модуля, тёмных - разумная доля."""
    matrix = qr_matrix(SAMPLE_URL)
    assert matrix.size == V4_MODULES
    assert len(matrix.cells) == V4_MODULES
    assert all(len(row) == V4_MODULES for row in matrix.cells)
    dark = matrix.dark_modules()
    assert DARK_MODULES_MIN <= dark <= DARK_MODULES_MAX


def test_qr_matrix_is_deterministic() -> None:
    """Один и тот же URL даёт идентичную матрицу."""
    assert qr_matrix(SAMPLE_URL) == qr_matrix(SAMPLE_URL)


def test_qr_matrix_for_long_url() -> None:
    """Длинный URL не ломает матрицу: размер растёт, тёмные модули есть."""
    tail = "section/" * 8
    long_url = f"{SAMPLE_URL}{tail}"
    matrix = qr_matrix(long_url)
    assert matrix.size > V4_MODULES
    assert matrix.dark_modules() > 0


def test_module_size_fits_qr_square() -> None:
    """Размер модуля: QR с тихой зоной точно вписан в квадрат QR_SIZE."""
    matrix = qr_matrix(SAMPLE_URL)
    module = module_size(matrix.size)
    total = matrix.size + 2 * QR_QUIET_ZONE
    assert module * total == pytest.approx(QR_SIZE)
    assert module > 0
