"""AST-скан сервисов: имена методов и kw-only параметры (без импорта Django).

Генератор остаётся статическим инструментом над репозиторием: источник
правды для связки "операция -> метод сервиса" - сами исходники сервисов
(какие файлы - решает glob из CodegenConfig, см. engine). Импорт
приложения (django.setup) не нужен.
"""

import ast
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TypeAlias

_FuncNode: TypeAlias = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass(frozen=True)
class ServiceMethod:
    """Публичный метод сервиса: имя, модуль, класс и kw-only параметры."""

    name: str
    module: str
    service: str
    params: tuple[str, ...]


def _iter_public_methods(
    service_files: Iterable[Path],
) -> Iterator[tuple[str, str, _FuncNode]]:
    for path in sorted(service_files):
        if path.stem == "__init__":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            for item in node.body:
                if isinstance(
                    item, ast.FunctionDef | ast.AsyncFunctionDef
                ) and not item.name.startswith("_"):
                    yield path.stem, node.name, item


def collect_service_methods(
    service_files: Iterable[Path],
) -> dict[str, ServiceMethod]:
    """{имя метода -> описание}; то же имя в двух сервисах - ошибка.

    Уникальность глобальная: файлы могут лежать в разных доменных
    приложениях, но автосвязка "операция -> метод" одна на проект.
    """
    methods: dict[str, ServiceMethod] = {}
    for module, service, item in _iter_public_methods(service_files):
        if item.name in methods:
            other = methods[item.name].service
            msg = (
                f"Метод {item.name} определён в {other}"
                f" и {service} - автосвязка неоднозначна"
            )
            raise ValueError(msg)
        methods[item.name] = _method_info(module, service, item)
    return methods


def _method_info(
    module: str,
    service: str,
    item: _FuncNode,
) -> ServiceMethod:
    """Имя и параметры метода; позиционные аргументы кроме self запрещены."""
    args = item.args
    positional = args.posonlyargs + args.args
    if [a.arg for a in positional] != ["self"]:
        msg = (
            f"{module}.{service}.{item.name}: все параметры, кроме self,"
            " должны быть kw-only (после *), иначе автосвязка не видит имена"
        )
        raise ValueError(msg)
    return ServiceMethod(
        name=item.name,
        module=module,
        service=service,
        params=tuple(a.arg for a in args.kwonlyargs),
    )
