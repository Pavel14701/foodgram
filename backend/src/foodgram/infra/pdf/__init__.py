"""Брендированный PDF "Список покупок" (пакет вместо модуля pdf.py).

Путь импорта сохранён для обратной совместимости:
``from foodgram.infra.pdf import FpdfShoppingListRenderer`` - на него
опираются DI (src/foodgram/infra/di.py, tests/di.py) и тесты.
"""

from foodgram.infra.pdf.renderer import FpdfShoppingListRenderer

__all__ = ["FpdfShoppingListRenderer"]
