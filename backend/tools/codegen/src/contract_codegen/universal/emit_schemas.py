"""Эмиттер schemas.py: msgspec-структуры схем контракта.

Гарантии порядка: обязательные поля идут до необязательных (требование
msgspec.Struct), схемы - в топологическом порядке по $ref-зависимостям
(без from __future__ import annotations аннотации вычисляются при
создании класса). Неподдерживаемые ключи схем - ошибка генерации.
"""

import re
import textwrap
from collections.abc import Iterable
from typing import Any, TypeIs

from contract_codegen.universal.pymap import NumericConstants, assert_supported
from contract_codegen.universal.structs import (
    format_constants,
    gen_field,
    gen_struct,
)

_LINE_LENGTH = 79
_DOCSTRING_INDENT = 4  # отступ на один уровень (модуль/класс/функция)
_QUOTE_LEN = 3  # """
# Однострочный: <4 пробела>"""<text>""" <= 79 -> len(text) <= 69
_SINGLE_LINE_MAX_LEN = _LINE_LENGTH - _DOCSTRING_INDENT - _QUOTE_LEN * 2
# Многострочный (первая строка):
# <4 пробела>"""<summary> <= 79 -> len(summary) <= 72
_SUMMARY_MAX_LEN = _LINE_LENGTH - _DOCSTRING_INDENT - _QUOTE_LEN
# Многострочный (основной текст): <4 пробела><line> <= 79 -> len(line) <= 75
_BODY_LINE_MAX_LEN = _LINE_LENGTH - _DOCSTRING_INDENT


def _schemas_imports(body: str, *, has_constants: bool) -> str:
    # ... без изменений ...
    stdlib_imports: list[str] = []
    if "Iterator[" in body:
        stdlib_imports.append("from collections.abc import Iterator")
    for mod in ("datetime", "decimal", "uuid"):
        if f"{mod}." in body:
            stdlib_imports.append(f"import {mod}")

    typing_names: list[str] = ["final"]
    if "Any" in body:
        typing_names.append("Any")
    for tok in ("Annotated", "Literal"):
        if f"{tok}[" in body:
            typing_names.append(tok)
    if has_constants:
        typing_names.append("Final")
    typing_names.sort()

    lines = [
        *stdlib_imports,
        f"from typing import {', '.join(typing_names)}",
        "",
        "import msgspec",
    ]
    return "\n".join(lines)


def gen_schemas(
    spec: dict[str, Any],
    skip_schemas: frozenset[str],
    file_header: str,
) -> str:
    """schemas.py целиком."""
    components: dict[str, Any] = spec["components"]["schemas"]
    names = [name for name in components if name not in skip_schemas]
    constants: NumericConstants = {}
    body = "\n".join(
        gen_struct(
            name,
            _schema_doc(components, name),
            _struct_fields(spec, components, name, constants=constants),
        )
        for name in _dependency_order(components, names)
    )
    imports = _schemas_imports(body, has_constants=bool(constants))
    const_block = format_constants(constants)
    return f"{file_header}{imports}\n\n\n{const_block}{body}"


def _schema_doc(components: dict[str, Any], name: str) -> str:
    """Docstring схемы: описание из спеки, отформатированное под PEP 257."""
    raw = components[name].get("description")
    if not (isinstance(raw, str) and (text := raw.strip())):
        return f"Схема {name} из контракта."
    return _format_docstring(text)


def _format_docstring(text: str) -> str:
    """YAML-описание -> PEP 257-совместимый docstring.

    - Склеивает переносы строк YAML (|) в один абзац.
    - Разделяет на summary (до первой точки с пробелом, <= 72 симв.) и
        description; между ними - пустая строка (D205).
    - Оборачивает: summary <= 72, description <= 75 - чтобы не ловить E501.
    - Закрывающие кавычки - на отдельной строке (PEP 257 для многострочных).
    """
    text = text.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')
    joined = " ".join(
        line.strip() for line in text.splitlines() if line.strip()
    )
    if len(joined) <= _SINGLE_LINE_MAX_LEN:
        return joined
    summary_end = 0
    for match in re.finditer(r"[.!?](?=\s|$)", joined):
        if match.end() <= _SUMMARY_MAX_LEN:
            summary_end = match.end()
            break
    if summary_end == 0 or summary_end >= len(joined):
        wrapped = textwrap.wrap(joined, width=_SINGLE_LINE_MAX_LEN)
        summary = wrapped[0]
        body = " ".join(wrapped[1:])
    else:
        summary = joined[:summary_end].rstrip()
        body = joined[summary_end:].lstrip()
    if not body:
        return summary
    body_wrapped = textwrap.wrap(
        body,
        width=_BODY_LINE_MAX_LEN,
        break_on_hyphens=False,
    )
    body_joined = "\n    ".join(body_wrapped)
    return f"{summary}\n\n    {body_joined}\n    "


def _struct_fields(
    spec: dict[str, Any],
    components: dict[str, Any],
    name: str,
    *,
    constants: NumericConstants,
) -> list[str]:
    """Поля схемы: сначала обязательные (msgspec), затем необязательные."""
    schema = components[name]
    assert_supported(schema, f"схема {name}")
    required_names = set(schema.get("required", []))
    is_input = name.endswith(("In", "Input"))
    props = sorted(
        schema.get("properties", {}).items(),
        key=lambda item: item[0] not in required_names,
    )
    return [
        gen_field(
            spec,
            prop_name,
            prop_schema,
            required=prop_name in required_names,
            is_input=is_input,
            owner=name,
            constants=constants,
        )
        for prop_name, prop_schema in props
    ]


def _dependency_order(
    components: dict[str, Any],
    names: list[str],
) -> list[str]:
    """Топо-сорт по $ref-зависимостям; цикл - ошибка; порядок сохраняется."""
    remaining = dict.fromkeys(names)
    emitted: set[str] = set()
    ordered: list[str] = []
    while remaining:
        ready = [
            name for name in remaining if refs_of(components[name]) <= emitted
        ]
        if not ready:
            msg = f"Циклические $ref между схемами: {sorted(remaining)}"
            raise ValueError(msg)
        ordered.extend(ready)
        emitted.update(ready)
        for name in ready:
            del remaining[name]
    return ordered


def _is_node(value: object) -> TypeIs[dict[str, Any] | list[Any]]:
    """Сужает Any-ноду спеки до dict/list для обхода $ref."""
    return isinstance(value, dict | list)


def refs_of(schema: dict[str, Any]) -> set[str]:
    """Все имена схем, на которые ссылается схема через $ref."""
    found: set[str] = set()
    stack: list[dict[str, Any] | list[Any]] = [schema]
    while stack:
        node = stack.pop()
        children: Iterable[Any]
        if isinstance(node, dict):
            if "$ref" in node:
                found.add(str(node["$ref"]).split("/")[-1])
            children = node.values()
        else:
            # В stack попадают только dict/list (фильтр _is_node при push)
            children = node
        stack.extend(c for c in children if _is_node(c))
    return found
