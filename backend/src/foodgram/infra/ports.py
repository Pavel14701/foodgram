"""Порт рендеринга PDF со списком покупок."""

from typing import Protocol


class ShoppingListPdfRendererPort(Protocol):
    """Контракт генератора PDF со списком покупок."""

    def render(self, items: list[tuple[str, str, int]]) -> bytes: ...
