"""Контракт: в описаниях спеки нет плейсхолдеров вне код-спанов.

Redoc рендерит description как HTML: плейсхолдер в угловых скобках вне
обратных кавычек (например, ``Token <auth_token>``) превращается в
пустой HTML-элемент и пропадает со страницы документации. Все такие
плейсхолдеры в description/summary обязаны жить внутри код-спана.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = pytest.mark.contract

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
BUNDLE_PATH = REPO_ROOT / "postman" / "specs" / "openapi.yaml"

#: Плейсхолдер вида <auth_token> или <int:...>: со строчной буквы,
#: без вложенных скобок и обратных кавычек; `<=` и сравнения не матчатся.
_PLACEHOLDER_RE = re.compile(r"<[a-z][a-zA-Z0-9_.:]{0,40}>")

#: Ключи, значения которых попадают на страницу документации.
_PROSE_KEYS = frozenset({"description", "summary"})


def _prose_strings(node: Any, key: str | None = None) -> list[str]:
    """Собирает все строки description/summary из дерева бандла."""
    if isinstance(node, dict):
        found: list[str] = []
        for child_key, value in node.items():
            child_name = str(child_key)
            next_key = child_name if child_name in _PROSE_KEYS else None
            found.extend(_prose_strings(value, next_key))
        return found
    if isinstance(node, list):
        collected: list[str] = []
        for item in node:
            collected.extend(_prose_strings(item, key))
        return collected
    if isinstance(node, str) and key is not None:
        return [node]
    return []


def _bare_placeholders(text: str) -> list[str]:
    """Плейсхолдеры в угловых скобках вне код-спанов (парность кавычек)."""
    bare: list[str] = []
    for match in _PLACEHOLDER_RE.finditer(text):
        if text[: match.start()].count("`") % 2 == 0:
            bare.append(match.group())
    return bare


@pytest.fixture(scope="module")
def bundle() -> Any:
    """Собранный бандл спецификации (yaml.safe_load даёт Any)."""
    return yaml.safe_load(BUNDLE_PATH.read_text(encoding="utf-8"))


def test_descriptions_have_no_bare_angle_placeholders(bundle: Any) -> None:
    """Плейсхолдеры <name> в description/summary сидят в код-спанах."""
    offenders: list[str] = []
    for text in _prose_strings(bundle):
        for placeholder in _bare_placeholders(text):
            excerpt = text[: text.find(placeholder) + len(placeholder)]
            excerpt = " ".join(excerpt.split())[-80:]
            offenders.append(f"{placeholder!r} в: ...{excerpt}")
    details = "\n".join(offenders)
    assert not offenders, (
        "Плейсхолдеры в угловых скобках вне код-спанов пропадают при"
        f" рендеринге Redoc; оберните их в `...`:\n{details}"
    )
