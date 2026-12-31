"""Ограничение размера исходников: не больше 1000 строк на файл.

Большие файлы плохо читаются и плохо ревьюятся: тест обходит все
отслеживаемые git'ом файлы с исходными расширениями и падает, если
хотя бы один превышает лимит. Сгенерированные артефакты и файлы данных
размер не ограничивает - они не редактируются руками; их перечень -
явный allowlist с обоснованием (в духе .gitattributes). Allowlist
самопроверяемый: каждый шаблон обязан совпадать хотя бы с одним
отслеживаемым файлом, иначе устаревшая запись ломает тест, а не
молча пропадает.
"""

import fnmatch
import os
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

#: Лимит строк на исходный файл.
LINE_LIMIT = 1000

#: Исходные расширения: только то, что редактируется руками или
#: существенно для чтения (сгенерированное - через allowlist).
SOURCE_EXTENSIONS = (
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".mjs",
    ".jsx",
    ".scss",
    ".css",
    ".sh",
    ".html",
    ".toml",
    ".ini",
    ".cfg",
    ".yml",
    ".yaml",
)

#: Файлы, на которые лимит не действует, с обоснованием (в духе
#: .gitattributes). Шаблоны fnmatch относительно корня репозитория.
ALLOWLIST: tuple[str, ...] = (
    # сгенерированные и производные артефакты: пересобираются из спеки
    # командой (bundle_spec, codegen, gen:api, postman_collection),
    # руками не правятся
    "frontend/src/api/generated/types.ts",
    "postman/specs/openapi.yaml",
    "docs/openapi.yaml",
    "postman/collections/**",
    "backend/tools/codegen/tests/goldens/**",
    # lock-файлы менеджеров зависимостей (npm, uv)
    "frontend/package-lock.json",
    "backend/uv.lock",
    # данные: справочник ингредиентов и фотографии лонгридов
    "data/**",
    # шрифты и картинки: бинарные, деление на строки не имеет смысла
    "*.otf",
    "*.woff2",
    "*.png",
    "*.jpg",
    "*.svg",
    "*.ico",
)


def _repo_root() -> Path:
    """Корень репозитория по родителям этого файла."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ".git").exists():
            return parent
    message = "не найден корень репозитория от " + str(here)
    raise AssertionError(message)


def _tracked_files(root: Path) -> list[str]:
    """Отслеживаемые файлы относительно корня (git ls-files)."""
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return [os.fsdecode(raw) for raw in result.stdout.split(b"\0") if raw]


def _line_count(root: Path, relative: str) -> int:
    """Число строк файла (разделителем считается перевод строки)."""
    raw = (root / relative).read_bytes()
    return len(raw.splitlines())


def test_allowlist_patterns_match_tracked_files() -> None:
    """Каждый шаблон allowlist совпадает хотя бы с одним файлом git."""
    tracked = _tracked_files(_repo_root())
    matched = {
        pattern: [path for path in tracked if fnmatch.fnmatch(path, pattern)]
        for pattern in ALLOWLIST
    }
    stale = [key for key, hits in matched.items() if not hits]
    assert not stale, "мертвые записи allowlist: " + ", ".join(stale)


def test_source_files_within_line_limit() -> None:
    """Ни один исходный файл не длиннее LINE_LIMIT строк."""
    root = _repo_root()
    too_long: list[tuple[str, int]] = []
    for relative in _tracked_files(root):
        if not relative.endswith(SOURCE_EXTENSIONS):
            continue
        if any(fnmatch.fnmatch(relative, p) for p in ALLOWLIST):
            continue
        lines = _line_count(root, relative)
        if lines > LINE_LIMIT:
            too_long.append((relative, lines))
    too_long.sort(key=lambda item: item[1], reverse=True)
    report = "; ".join(f"{path}: {lines}" for path, lines in too_long)
    assert not too_long, f"файлы длиннее {LINE_LIMIT} строк: {report}"
