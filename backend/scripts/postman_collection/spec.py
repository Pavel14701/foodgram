"""Чтение бандла контракта: разрешение ссылок и обход операций."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from scripts.postman_collection.constants import (
    METHODS,
    TAGS_KEY,
    GenerationError,
)


def _resolve_ref(document: Mapping[str, Any], ref: str) -> Any:
    """Разрешает локальную ссылку бандла вида #/components/schemas/Name."""
    if not ref.startswith("#/"):
        msg = f"ожидалась локальная ссылка бандла, получено: {ref!r}"
        raise GenerationError(msg)
    node: Any = document
    for token in ref[2:].split("/"):
        if not isinstance(node, Mapping) or token not in node:
            node_type = type(node).__name__
            msg = (
                f"ссылка {ref!r} не разрешается в бандле"
                f" (тип узла: {node_type})"
            )
            raise GenerationError(msg)
        node = node[token]
    return node


def _resolve(node: Any, document: Mapping[str, Any]) -> Any:
    """Спускается по цепочке $ref до обычного узла."""
    seen: set[str] = set()
    while isinstance(node, Mapping) and "$ref" in node:
        ref = str(node["$ref"])
        if ref in seen:
            msg = f"циклическая ссылка {ref!r}"
            raise GenerationError(msg)
        seen.add(ref)
        node = _resolve_ref(document, ref)
    return node


def _pick_example(schema: Mapping[str, Any]) -> Any:
    """Пример схемы: `example` или первый из `examples`."""
    if "example" in schema:
        return schema["example"]
    examples = schema.get("examples")
    if not examples:
        return None
    if isinstance(examples, list):
        return examples[0]
    if isinstance(examples, Mapping):
        first = next(iter(examples.values()))
        if isinstance(first, Mapping) and "value" in first:
            return first["value"]
        return first
    return None


def _resolved_example(schema: Any, document: Mapping[str, Any]) -> Any:
    """Пример схемы с учётом $ref на компонент."""
    resolved = _resolve(schema, document)
    if isinstance(resolved, Mapping):
        return _pick_example(resolved)
    return None


def _iter_operations(
    document: Mapping[str, Any],
) -> Iterator[tuple[str, str, str, Mapping[str, Any]]]:
    """Проходит по бандлу: (путь, метод, тег, операция)."""
    paths = document.get("paths", {})
    for path, path_item in paths.items():
        if not isinstance(path_item, Mapping):
            continue
        for method in METHODS:
            operation = path_item.get(method)
            if isinstance(operation, Mapping):
                tags = operation.get(TAGS_KEY) or []
                tag = str(tags[0]) if tags else ""
                yield str(path), method, tag, operation


def _operation_of(
    document: Mapping[str, Any], operation_id: str
) -> tuple[str, str, Mapping[str, Any]]:
    """(путь, метод, операция) по operationId; ошибка, если нет."""
    for path, method, _tag, operation in _iter_operations(document):
        if str(operation.get("operationId")) == operation_id:
            return path, method, operation
    msg = f"операция {operation_id} не найдена в бандле"
    raise GenerationError(msg)
