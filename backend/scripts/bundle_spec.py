"""Сборка монолитного бандла OpenAPI из модульных исходников.

Читает модульные исходники из ``postman/specs/`` и собирает
самодостаточный монолит ``postman/specs/openapi.yaml`` - единственный
вход для потребителей контракта: кодогенератора (backend/tools/codegen,
читает через msgspec.yaml), vacuum-линтера (docker), Postman и Swagger
UI. Бандл лежит рядом с исходниками намеренно: потребители указывают на
один стабильный путь postman/specs/openapi.yaml.

Структура дерева исходников (``postman/specs/``):
- ``root.yaml`` - openapi, info, tags, servers,
  components.securitySchemes; секций ``paths`` в нём нет;
- ``paths/*.yaml`` - отображения путь -> path-item (без обёртки
  ``paths:``); сливаются в бандл под ``paths`` в фиксированном порядке:
  auth, users, subscriptions, mailings, uploads, recipes, catalog;
- ``schemas/*.yaml`` - отображения имя -> схема (без обёртки
  ``components:``); сливаются под ``components.schemas`` в порядке:
  common, auth, users, mailings, recipes, uploads;
- ``parameters.yaml`` / ``responses.yaml`` - отображения имя -> объект,
  становятся ``components.parameters`` / ``components.responses``.

Порядок верхнего уровня в бандле: открытый из root.yaml, но ``paths``
вставляется сразу перед ``components``; внутри ``components`` порядок:
securitySchemes (из root.yaml), parameters, responses, schemas.

Политика ссылок:
- перекрёстные ссылки в исходниках - относительные POSIX-пути
  (``../schemas/users.yaml#/UserPublicOut``) с указателем-именем узла;
  при сборке они ПЕРЕЗАПИСЫВАЮТСЯ на локальные указатели бандла
  (``#/components/schemas/UserPublicOut``);
- внутрифайловые ссылки - ``#/Имя`` относительно своего файла;
  перезаписываются с учётом места файла в структуре;
- URL-ссылки (любой scheme://), абсолютные пути, ссылки вне
  ``postman/specs/``, файлы вне структуры (свой бандл openapi.yaml
  разрешён), дубли ключей при
  слиянии, битые файлы и указатели, оставшиеся внешние ссылки и циклы
  в собранном бандле - громкие ошибки (``BundleSpecError``, русский
  текст);
- якоря/алиасы YAML в исходниках раскрываются: бандл самодостаточен;
- порядок ключей сохраняется из исходников; вывод детерминирован:
  один дампер, фиксированные опции, UTF-8 и LF - пересборка тех же
  исходников даёт побайтово тот же файл (на этом стоит CI-проверка).

Запуск:
    python -m scripts.bundle_spec          # пересобрать и записать
    python -m scripts.bundle_spec --check  # сверить без записи (CI)

Код возврата: 0 - бандл записан/актуален, 1 - ошибка или расхождение.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit

import yaml

BACKEND_ROOT: Path = Path(__file__).resolve().parents[1]
REPO_ROOT: Path = BACKEND_ROOT.parent
SOURCES_ROOT: Path = REPO_ROOT / "postman" / "specs"
BUNDLE_PATH: Path = REPO_ROOT / "postman" / "specs" / "openapi.yaml"
BUNDLE_REL: Path = BUNDLE_PATH.relative_to(REPO_ROOT)

ROOT_SOURCE_NAME = "root.yaml"
PATHS_DIR = "paths"
SCHEMAS_DIR = "schemas"
PARAMETERS_SOURCE = "parameters.yaml"
RESPONSES_SOURCE = "responses.yaml"
# Артефакт сборки лежит рядом с исходниками по дизайну: потребители
# (кодоген, vacuum, Postman) указывают на один стабильный путь. Поэтому
# собственный бандл исключается из проверки посторонних файлов - по
# точному совпадению имени в корне дерева исходников.
BUNDLE_SOURCE_NAME = "openapi.yaml"
# Фиксированный порядок слияния - часть контракта сборки: он задаёт
# порядок ключей секций бандла (порядок ВНУТРИ файлов сохраняется).
PATHS_SOURCES: tuple[str, ...] = (
    "auth.yaml",
    "users.yaml",
    "subscriptions.yaml",
    "mailings.yaml",
    "uploads.yaml",
    "recipes.yaml",
    "catalog.yaml",
)
SCHEMAS_SOURCES: tuple[str, ...] = (
    "common.yaml",
    "auth.yaml",
    "users.yaml",
    "mailings.yaml",
    "recipes.yaml",
    "uploads.yaml",
)

REF_KEY = "$ref"
LOCAL_REF_PREFIX = "#"
POINTER_SEPARATOR = "/"
COMPONENTS_KEY = "components"
PATHS_KEY = "paths"
# Глубина пути файла второго уровня (paths/*.yaml, schemas/*.yaml).
NESTED_SOURCE_DEPTH = 2
DUMP_WIDTH = 100
DIFF_SNIPPET_LIMIT = 120
BUNDLE_REL_POSIX = BUNDLE_REL.as_posix()
BUNDLE_LABEL = f"{BUNDLE_REL_POSIX} (бандл)"

logger = logging.getLogger(__name__)


class BundleSpecError(Exception):
    """Громкая ошибка сборки бандла (сообщение - по-русски)."""


def _validate_file_part(file_part: str, ref: str) -> None:
    """Отвергает URL- и абсолютные ссылки (громкие ошибки)."""
    parts = urlsplit(file_part)
    if parts.scheme or parts.netloc:
        msg = (
            f"$ref {ref!r} - внешний URL/URI, запрещено: разрешены только"
            " относительные пути к файлам внутри postman/specs/"
        )
        raise BundleSpecError(msg)
    if (
        file_part.startswith(("/", "\\"))
        or "\\" in file_part
        or Path(file_part).is_absolute()
    ):
        msg = (
            f"$ref {ref!r} - абсолютный путь или обратные слэши,"
            " запрещено: разрешены только относительные POSIX-пути"
            " внутри postman/specs/"
        )
        raise BundleSpecError(msg)


def _pointer_segments(pointer: str, ref: str) -> tuple[str, ...]:
    """Разбирает указатель ``#/a/b`` на сегменты (с ~0/~1-раскодировкой)."""
    if not pointer.startswith(POINTER_SEPARATOR):
        msg = (
            f"$ref {ref!r}: некорректный указатель {pointer!r} -"
            " ожидается форма '#/имя/узла'"
        )
        raise BundleSpecError(msg)
    segments = tuple(
        token.replace("~1", POINTER_SEPARATOR).replace("~0", "~")
        for token in pointer.split(POINTER_SEPARATOR)[1:]
    )
    if not segments:
        msg = f"$ref {ref!r}: пустой указатель {pointer!r}"
        raise BundleSpecError(msg)
    return segments


def _resolve_pointer(document: Any, pointer: str, where: str, ref: str) -> Any:
    """Проходит JSON Pointer по документу; ошибка - если узла нет."""
    current = document
    for token in _pointer_segments(pointer, ref):
        current = _pointer_step(current, token, pointer, where, ref)
    return current


def _pointer_step(
    current: Any, token: str, pointer: str, where: str, ref: str
) -> Any:
    """Один шаг указателя по отображению или последовательности."""
    if isinstance(current, dict):
        if token not in current:
            msg = (
                f"$ref {ref!r}: указатель '#'{pointer} не найден в {where}"
                f" (нет ключа {token!r})"
            )
            raise BundleSpecError(msg)
        return current[token]
    if isinstance(current, list):
        if not token.isdecimal():
            msg = (
                f"$ref {ref!r}: указатель '#'{pointer} не найден в {where}"
                f" (нет индекса {token!r})"
            )
            raise BundleSpecError(msg)
        index = int(token)
        if index >= len(current):
            msg = (
                f"$ref {ref!r}: указатель '#'{pointer} не найден в {where}"
                f" (нет индекса {token!r})"
            )
            raise BundleSpecError(msg)
        return current[index]
    msg = (
        f"$ref {ref!r}: указатель '#'{pointer} упирается в скаляр в"
        f" {where} (нет узла {token!r})"
    )
    raise BundleSpecError(msg)


def _escape_segment(segment: str) -> str:
    """Кодирует сегмент указателя при сборке ссылки (~0, ~1)."""
    return segment.replace("~", "~0").replace("/", "~1")


def _merge_prefix(relative: PurePosixPath) -> tuple[str, ...]:
    """Префикс указателя бандла, куда попадает содержимое файла."""
    parts = relative.parts
    if parts == (ROOT_SOURCE_NAME,):
        return ()
    if len(parts) == NESTED_SOURCE_DEPTH and parts[0] == PATHS_DIR:
        return (PATHS_KEY,)
    if len(parts) == NESTED_SOURCE_DEPTH and parts[0] == SCHEMAS_DIR:
        return (COMPONENTS_KEY, "schemas")
    if parts == (PARAMETERS_SOURCE,):
        return (COMPONENTS_KEY, "parameters")
    if parts == (RESPONSES_SOURCE,):
        return (COMPONENTS_KEY, "responses")
    msg = (
        f"Файл {relative.as_posix()} не входит в структуру"
        " postman/specs (ожидались root.yaml, paths/*.yaml,"
        " schemas/*.yaml, parameters.yaml, responses.yaml)"
    )
    raise BundleSpecError(msg)


class _SourceLoader:
    """Загрузчик YAML-файлов исходников с кэшем и проверкой границ."""

    def __init__(self, sources_root: Path) -> None:
        self._sources_root = sources_root.resolve()
        self._cache: dict[Path, Any] = {}

    def load(self, path: Path, ref: str) -> Any:
        """Читает и разбирает YAML-файл (один раз на файл)."""
        resolved = path.resolve()
        if not resolved.is_relative_to(self._sources_root):
            msg = (
                f"$ref {ref!r} ведёт вне корня исходников postman/specs"
                f" ({resolved})"
            )
            raise BundleSpecError(msg)
        if not resolved.is_file():
            msg = f"$ref {ref!r}: файл не найден: {resolved}"
            raise BundleSpecError(msg)
        if resolved not in self._cache:
            self._cache[resolved] = self._read_yaml(resolved)
        return self._cache[resolved]

    def _read_yaml(self, path: Path) -> Any:
        """Читает файл с диска и разбирает YAML (громкие ошибки)."""
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            msg = f"Не удалось прочитать {path}: {exc}"
            raise BundleSpecError(msg) from exc
        try:
            return yaml.safe_load(raw)
        except yaml.YAMLError as exc:
            msg = f"Не удалось разобрать YAML в {path}: {exc}"
            raise BundleSpecError(msg) from exc


class _Assembler:
    """Собирает бандл: слияние по структуре + перезапись ссылок."""

    def __init__(self, loader: _SourceLoader, sources_root: Path) -> None:
        self._loader = loader
        self._sources_root = sources_root.resolve()
        self._root_source = self._sources_root / ROOT_SOURCE_NAME

    def assemble(self) -> dict[str, Any]:
        """Сливает исходники по структуре и перезаписывает ссылки."""
        root = self._loader.load(self._root_source, ROOT_SOURCE_NAME)
        if not isinstance(root, dict):
            root_type = type(root).__name__
            msg = (
                f"Корневой файл {self._root_source} должен быть"
                f" YAML-отображением (получен {root_type})"
            )
            raise BundleSpecError(msg)
        if PATHS_KEY in root:
            msg = (
                f"{ROOT_SOURCE_NAME} не должен содержать секцию"
                f" {PATHS_KEY} - она собирается из {PATHS_DIR}/*.yaml"
            )
            raise BundleSpecError(msg)
        components = self._merge_components(root)
        paths = self._merge_paths()
        bundle: dict[str, Any] = {}
        for key, value in root.items():
            if key == COMPONENTS_KEY:
                # Порядок монолита: paths вставляется перед components.
                bundle[PATHS_KEY] = paths
                bundle[COMPONENTS_KEY] = components
            else:
                bundle[key] = self._rewrite_value(value, self._root_source)
        if COMPONENTS_KEY not in bundle:
            bundle[PATHS_KEY] = paths
            bundle[COMPONENTS_KEY] = components
        return bundle

    def _merge_components(self, root: Mapping[str, Any]) -> dict[str, Any]:
        """Собирает components: root + parameters + responses + schemas."""
        root_components = root.get(COMPONENTS_KEY, {})
        if not isinstance(root_components, dict):
            msg = f"components в {ROOT_SOURCE_NAME} должен быть отображением"
            raise BundleSpecError(msg)
        components: dict[str, Any] = {
            key: self._rewrite_value(value, self._root_source)
            for key, value in root_components.items()
        }
        parameters = self._load_map(PARAMETERS_SOURCE)
        responses = self._load_map(RESPONSES_SOURCE)
        merged: dict[str, dict[str, Any]] = {
            "parameters": self._rewrite_value(
                parameters,
                self._sources_root / PARAMETERS_SOURCE,
            ),
            "responses": self._rewrite_value(
                responses,
                self._sources_root / RESPONSES_SOURCE,
            ),
            "schemas": self._merge_schemas(),
        }
        for section, document in merged.items():
            if section in components:
                msg = (
                    f"Конфликт структуры: {COMPONENTS_KEY}.{section} задан"
                    f" и в {ROOT_SOURCE_NAME}, и собирается из файлов"
                    " структуры"
                )
                raise BundleSpecError(msg)
            components[section] = document
        return components

    def _merge_paths(self) -> dict[str, Any]:
        """Сливает paths/*.yaml в фиксированном порядке PATHS_SOURCES."""
        merged: dict[str, Any] = {}
        for name in PATHS_SOURCES:
            self._merge_file(merged, f"{PATHS_DIR}/{name}")
        return merged

    def _merge_schemas(self) -> dict[str, Any]:
        """Сливает schemas/*.yaml в фиксированном порядке SCHEMAS_SOURCES."""
        merged: dict[str, Any] = {}
        for name in SCHEMAS_SOURCES:
            self._merge_file(merged, f"{SCHEMAS_DIR}/{name}")
        return merged

    def _merge_file(self, merged: dict[str, Any], relative: str) -> None:
        """Добавляет содержимое файла-отображения в слияние (с дубль-чеком)."""
        document = self._load_map(relative)
        origin = self._sources_root / relative
        for key, value in document.items():
            if key in merged:
                msg = (
                    f"Дубликат ключа {key!r} при слиянии исходников"
                    f" (файл {relative})"
                )
                raise BundleSpecError(msg)
            merged[key] = self._rewrite_value(value, origin)

    def _load_map(self, relative: str) -> dict[str, Any]:
        """Загружает файл-отображение (имя -> объект)."""
        path = self._sources_root / relative
        document = self._loader.load(path, relative)
        if not isinstance(document, dict):
            msg = f"Файл {relative} должен быть YAML-отображением"
            raise BundleSpecError(msg)
        return document

    def _rewrite_value(self, node: Any, origin: Path) -> Any:
        """Рекурсивно перезаписывает $ref поддерева из файла origin."""
        if isinstance(node, dict):
            return {
                key: (
                    self._rewrite_ref(value, origin)
                    if key == REF_KEY and isinstance(value, str)
                    else self._rewrite_value(value, origin)
                )
                for key, value in node.items()
            }
        if isinstance(node, list):
            return [self._rewrite_value(item, origin) for item in node]
        return node

    def _rewrite_ref(self, ref: str, origin: Path) -> str:
        """Перезаписывает одну ссылку на локальный указатель бандла."""
        if ref.startswith(LOCAL_REF_PREFIX):
            start = len(LOCAL_REF_PREFIX)
            target, pointer = origin, ref[start:]
        else:
            file_part, _, pointer = ref.partition("#")
            _validate_file_part(file_part, ref)
            if not pointer:
                msg = (
                    f"$ref {ref!r} без указателя '#/имя' не поддерживается:"
                    " слияние файлов фиксировано структурой"
                )
                raise BundleSpecError(msg)
            target = (origin.parent / file_part).resolve()
        # Сначала границы и существование: load проверяет, что цель
        # внутри дерева исходников (вне корня - громкая ошибка до
        # вычисления префикса).
        document = self._loader.load(target, ref)
        relative = PurePosixPath(
            target.relative_to(self._sources_root).as_posix()
        )
        # Указатель обязан существовать в исходном файле - иначе битая
        # ссылка всплыла бы уже в собранном бандле.
        _resolve_pointer(document, pointer, target.name, ref)
        segments = _merge_prefix(relative) + _pointer_segments(pointer, ref)
        return (
            LOCAL_REF_PREFIX
            + POINTER_SEPARATOR
            + POINTER_SEPARATOR.join(
                _escape_segment(segment) for segment in segments
            )
        )


def _collect_refs(node: Any) -> list[str]:
    """Собирает все $ref-строки поддерева (в порядке обхода)."""
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == REF_KEY and isinstance(value, str):
                found.append(value)
            else:
                found.extend(_collect_refs(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_collect_refs(item))
    return found


def _local_pointer(ref: str) -> str:
    """Отделяет указатель локальной ссылки; внешние - громкая ошибка."""
    if not ref.startswith(LOCAL_REF_PREFIX):
        msg = f"В бандле осталась внешняя ссылка: {ref!r}"
        raise BundleSpecError(msg)
    start = len(LOCAL_REF_PREFIX)
    return ref[start:]


def _visit_pointer(
    bundle: dict[str, Any],
    pointer: str,
    stack: list[str],
    done: set[str],
) -> None:
    """Обходит узел по указателю и проверяет вложенные ссылки."""
    if pointer in done:
        return
    if pointer in stack:
        chain = " -> ".join(
            f"{LOCAL_REF_PREFIX}{item}" for item in [*stack, pointer]
        )
        msg = f"Циклическая ссылка в собранном бандле: {chain}"
        raise BundleSpecError(msg)
    stack.append(pointer)
    node = _resolve_pointer(bundle, pointer, BUNDLE_LABEL, pointer)
    for ref in _collect_refs(node):
        _visit_pointer(bundle, _local_pointer(ref), stack, done)
    stack.pop()
    done.add(pointer)


def _validate_bundle(bundle: dict[str, Any]) -> None:
    """Самопроверка бандла: ссылки разрешимы, циклов нет.

    Обход по графу ссылок: каждая локальная ссылка обязана указывать
    на существующий узел бандла; повторный вход в узел с текущей
    цепочки обхода - цикл (громкая ошибка).
    """
    stack: list[str] = []
    done: set[str] = set()
    for ref in _collect_refs(bundle):
        _visit_pointer(bundle, _local_pointer(ref), stack, done)


def _represent_str(dumper: _BundleDumper, data: str) -> Any:
    """Многострочные строки - литеральным блоком (стиль ``|`` монолита).

    Если блок небезопасен (например, есть пробелы в концах строк),
    эмиттер сам откатится на double-quoted - parsed-equality не меняется.
    """
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


class _BundleDumper(yaml.SafeDumper):
    """Дампер бандла: алиасы раскрыты, списки с отступом как в монолите."""

    def ignore_aliases(self, data: Any) -> bool:
        return True

    def increase_indent(
        self, flow: bool = False, indentless: bool = False
    ) -> None:
        # Дефолтный PyYAML печатает элементы списков без отступа под
        # ключом (indentless); стиль монолита - с отступом.
        super().increase_indent(flow, False)


_BundleDumper.add_representer(str, _represent_str)


def _dump_bundle(document: dict[str, Any]) -> str:
    """Детерминированный дамп: порядок ключей как в исходниках."""
    return yaml.dump(
        document,
        Dumper=_BundleDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=DUMP_WIDTH,
    )


def _check_no_stray_files(sources_root: Path) -> None:
    """YAML-файлы вне структуры исходников запрещены (защита от опечаток).

    Файл с опечаткой в имени (например, ``paths/recipess.yaml``) иначе
    молча не попал бы в бандл - часть операций контракта пропала бы.
    Исключение - собственный бандл ``openapi.yaml``: артефакт сборки
    лежит в корне дерева исходников рядом с ними по дизайну, потребители
    указывают на один стабильный путь (точное совпадение имени файла).
    """
    known = {
        (ROOT_SOURCE_NAME,),
        (PARAMETERS_SOURCE,),
        (RESPONSES_SOURCE,),
        (BUNDLE_SOURCE_NAME,),
        *((PATHS_DIR, name) for name in PATHS_SOURCES),
        *((SCHEMAS_DIR, name) for name in SCHEMAS_SOURCES),
    }
    for path in sorted(sources_root.rglob("*.yaml")):
        relative = PurePosixPath(path.relative_to(sources_root).as_posix())
        if relative.parts not in known:
            msg = (
                f"Файл {relative.as_posix()} не входит в структуру"
                " postman/specs (ожидались root.yaml, paths/*.yaml,"
                " schemas/*.yaml, parameters.yaml, responses.yaml)"
            )
            raise BundleSpecError(msg)


def build_bundle(sources_root: Path) -> str:
    """Собирает текст бандла из дерева исходников (без записи)."""
    root = sources_root / ROOT_SOURCE_NAME
    if not root.is_file():
        msg = (
            f"Не найден корневой исходник модульной спеки: {root}."
            " Ожидались исходники в postman/specs/ (root.yaml,"
            " paths/*.yaml, schemas/*.yaml, parameters.yaml,"
            " responses.yaml)."
        )
        raise BundleSpecError(msg)
    _check_no_stray_files(sources_root)
    loader = _SourceLoader(sources_root)
    assembler = _Assembler(loader, sources_root)
    bundle = assembler.assemble()
    _validate_bundle(bundle)
    return _dump_bundle(bundle)


def write_bundle(sources_root: Path, bundle_path: Path) -> int:
    """Собирает и записывает бандл (UTF-8, LF); возвращает число строк."""
    text = build_bundle(sources_root)
    bundle_path.write_bytes(text.encode("utf-8"))
    return text.count("\n")


def check_bundle(sources_root: Path, bundle_path: Path) -> str | None:
    """Сверяет пересобранный бандл с закоммиченным файлом.

    Возвращает None при побайтовом совпадении, иначе - короткую
    сводку отличий для CI.
    """
    rebuilt = build_bundle(sources_root)
    if not bundle_path.is_file():
        return f"Закоммиченный бандл не найден: {bundle_path}"
    committed = bundle_path.read_bytes().decode("utf-8")
    if committed == rebuilt:
        return None
    return _diff_summary(committed, rebuilt)


def _diff_summary(committed: str, rebuilt: str) -> str:
    """Короткая сводка отличий закоммиченного и пересобранного бандла."""
    committed_lines = committed.splitlines()
    rebuilt_lines = rebuilt.splitlines()
    lines = [
        f"Бандл {BUNDLE_REL.as_posix()} отличается от пересобранного:",
        f"  строк в закоммиченном: {len(committed_lines)}",
        f"  строк в пересобранном: {len(rebuilt_lines)}",
    ]
    for number, (old, new) in enumerate(
        zip(committed_lines, rebuilt_lines, strict=False),
        start=1,
    ):
        if old != new:
            lines.append(f"  первое отличие - строка {number}:")
            lines.append(f"    закоммичено: {old[:DIFF_SNIPPET_LIMIT]}")
            lines.append(f"    пересобрано: {new[:DIFF_SNIPPET_LIMIT]}")
            break
    lines.append("Обновите бандл: python -m scripts.bundle_spec")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа CLI: сборка или проверка; возвращает код возврата."""
    parser = argparse.ArgumentParser(
        description=(
            f"Собирает {BUNDLE_REL.as_posix()} из"
            f" {(SOURCES_ROOT / ROOT_SOURCE_NAME).relative_to(REPO_ROOT)}"
        ),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="не писать файл, только сверить с закоммиченным (для CI)",
    )
    args = parser.parse_args(argv)
    try:
        if args.check:
            return _run_check()
        lines = write_bundle(SOURCES_ROOT, BUNDLE_PATH)
    except BundleSpecError as exc:
        logger.error("Ошибка сборки бандла: %s", exc)
        return 1
    logger.info("Бандл записан: %s (%s строк)", BUNDLE_REL_POSIX, lines)
    return 0


def _run_check() -> int:
    """Режим --check: сверка без записи; 0 - актуален, 1 - разошёлся."""
    summary = check_bundle(SOURCES_ROOT, BUNDLE_PATH)
    if summary is None:
        logger.info(
            "Бандл %s актуален (совпадает с модульными исходниками)",
            BUNDLE_REL_POSIX,
        )
        return 0
    logger.error("%s", summary)
    return 1


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stdout,
        format="%(message)s",
    )
    sys.exit(main())
