"""Фасад примитивов rate-limit (реализация - api/rate_limit.py).

Модуль оставлен точкой входа доменной логики: ``foodgram/logic.py``
(его AST сканирует кодогенератор, правки чужи) обращается к примитивам
через ``from api import throttle`` - имена должны жить здесь.
"""

from api.rate_limit import (
    enforce_window,
    window_count,
    window_count_peek,
    window_reset,
)

__all__ = [
    "enforce_window",
    "window_count",
    "window_count_peek",
    "window_reset",
]
