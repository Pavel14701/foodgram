"""QR-коды для PDF "Список покупок": матрицы segno, без растров.

segno - чистый Python без Pillow: QR печатается в PDF вектором - чёрные
модули ``rect(style="F")`` поверх белой подложки. Здесь только логика
матрицы и геометрии модуля; отрисовка - document.py.
"""

from dataclasses import dataclass
from typing import Final

import segno

from foodgram.infra.pdf.constants import QR_QUIET_ZONE, QR_SIZE

#: Уровень коррекции ошибок "M" (~15%): запас на печать и повреждения.
ERROR_LEVEL: Final[str] = "m"


@dataclass(frozen=True, slots=True)
class QRMatrix:
    """Квадратная булева матрица QR-кода: True - тёмный модуль."""

    cells: tuple[tuple[bool, ...], ...]

    @property
    def size(self) -> int:
        """Число модулей по стороне (без тихой зоны)."""
        return len(self.cells)

    def dark_modules(self) -> int:
        """Число тёмных модулей матрицы."""
        return sum(row.count(True) for row in self.cells)


def qr_matrix(url: str) -> QRMatrix:
    """Матрица QR-кода URL с коррекцией ошибок "M"."""
    code = segno.make(url, error=ERROR_LEVEL)
    return QRMatrix(
        cells=tuple(
            tuple(bool(module) for module in row) for row in code.matrix
        ),
    )


def module_size(matrix_size: int) -> float:
    """Сторона модуля в мм: QR с тихой зоной вписан в квадрат QR_SIZE."""
    return QR_SIZE / (matrix_size + 2 * QR_QUIET_ZONE)
