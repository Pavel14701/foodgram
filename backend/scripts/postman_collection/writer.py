"""Запись и сверка файлов коллекции: YAML-дамп, диск, режим --check."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from scripts.postman_collection.constants import COLLECTION_DIR, REPO_ROOT


class _CollectionDumper(yaml.SafeDumper):
    """Дампер коллекции: алиасы запрещены, вложенные списки с отступом."""

    def ignore_aliases(self, data: Any) -> bool:
        return True

    def increase_indent(
        self, flow: bool = False, indentless: bool = False
    ) -> None:
        super().increase_indent(flow, False)


def _represent_str(dumper: _CollectionDumper, data: str) -> Any:
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_CollectionDumper.add_representer(str, _represent_str)


def _dump_yaml(data: Any) -> str:
    """Детерминированный YAML: порядок ключей как в переданном словаре."""
    return yaml.dump(
        data,
        Dumper=_CollectionDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=1000,
    )


def _relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def write_collection(
    files: Mapping[Path, str], files_root: Path = COLLECTION_DIR
) -> int:
    """Записывает файлы коллекции, удаляя сторонние файлы каталога."""
    expected = set(files)
    existing = sorted(files_root.rglob("*"))
    for child in existing:
        if child.is_file() and child not in expected:
            child.unlink()
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    for child in reversed(existing):
        if child.is_dir() and not any(child.iterdir()):
            child.rmdir()
    return len(files)


def check_collection(
    files: Mapping[Path, str], files_root: Path = COLLECTION_DIR
) -> str | None:
    """Сверяет файлы на диске с ожидаемыми; None - совпадают."""
    problems: list[str] = []
    for path, text in sorted(files.items()):
        label = _relative(path)
        if not path.is_file():
            problems.append(f"нет файла: {label}")
            continue
        if path.read_bytes().decode("utf-8") != text:
            problems.append(f"отличается: {label}")
    expected = set(files)
    for child in sorted(files_root.rglob("*")):
        if child.is_file() and child not in expected:
            label = _relative(child)
            problems.append(f"лишний файл: {label}")
    if not problems:
        return None
    return "\n".join(["Коллекция отличается от сгенерированной:", *problems])
