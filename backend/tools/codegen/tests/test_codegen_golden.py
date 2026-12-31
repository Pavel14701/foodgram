"""Голден-тесты кодогенератора: вывод contract-codegen байт-в-байт.

Полный процесс (contract_codegen.drf.engine.generate: build_artifacts +
isort/ruff-форматирование) гоняется на боевой спеке (postman/specs/
openapi.yaml + реальные сервисы) и на минимальных фикстурных спеках из
golden_specs/, после чего каждый из 10 сгенерированных файлов
сверяется байт-в-байт с фикстурой goldens/. Рефакторинг contract_codegen
не может тихо поменять транспортный слой.

Кейсы synthetic/<name> покрывают по одной "хитрой" фиче генератора:
nullable-union (type-список с "null" и anyOf), enum -> Literal, вложенные
массивы с item-level Meta, конверт пагинации контракта, raw/text-ответ,
binary-файл, webhooks (отсутствующая секция и заполненная).

Регенерация фикстур: ``UPDATE_GOLDENS=1 uv run pytest
tools/codegen/tests/test_codegen_golden.py`` - фикстуры
перезаписываются актуальным выводом; расхождение в git diff нужно
просмотреть и принять осознанно.

Единственная нормализация - переводы строк (CR LF -> LF): фикстуры
хранятся с LF (как их хранит git: ``.gitattributes: * text=auto``),
а write_generated пишет файлы текстом, то есть с os.linesep (CRLF на
Windows). Остальные байты сравниваются строго.

Фикстуры снимаются в том же окружении форматтеров, что и боевая
генерация: isort/ruff находят tools/codegen/pyproject.toml вверх по
дереву (копия конфига форматтеров backend), поэтому временные out_dir
создаются внутри tools/codegen/tests/, а не в системном tmp.
Синтетические спеки сервисов не требуют: методы синтезируются из
спеки (contract_codegen.drf.operations), services_glob указывает на
временную директорию с одним посторонним сервисом (glob с нулём
совпадений - ошибка генератора, а посторонние методы автосвязку не
трогают).
"""

import os
import shutil
from dataclasses import replace
from itertools import zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from contract_codegen.drf.engine import generate
from contract_codegen.foodgram.entry import CONFIG
from contract_codegen.universal.render import CodegenConfig

TESTS_DIR = Path(__file__).resolve().parent
GOLDENS_DIR = TESTS_DIR / "goldens"
SYNTHETIC_SPECS_DIR = TESTS_DIR / "golden_specs"

#: Регенерация фикстур вместо сверки с ними (см. докстринг модуля).
UPDATE_GOLDENS = os.environ.get("UPDATE_GOLDENS") == "1"

REAL_CASE = "real_spec"

#: Синтетические спеки: golden_specs/<name>.yaml -> фикстура
#: goldens/synthetic/<name>/.
SYNTHETIC_CASES: tuple[str, ...] = (
    "nullable_union",
    "enum_literal",
    "nested_arrays_meta",
    "pagination_envelope",
    "raw_text_response",
    "binary_file",
    "webhooks_empty",
    "webhooks_events",
)

#: Точный набор файлов генерации: новый или удалённый файл ломает тест
#: осознанно - набор фикстур меняется только через UPDATE_GOLDENS=1.
#: Фикстура файла <name> хранится рядом как <name>.txt: файлы *.py под
#: tests/ проверяются mypy (files = tests), а сгенерированный код как
#: отдельные модули не проверяем - сравниваем только байты.
#: Базовый набор файлов; реестры binary/webhooks эмитятся только при
#: наличии соответствующих разделов в спеке (пустой реестр никем не
#: потребляется, поэтому файл не создаётся).
#: Ядро любого запуска: шаблоны, контракт, конверт спеки, роутер.
CORE_FILES: frozenset[str] = frozenset(
    {
        "actor.py",
        "auth.py",
        "contracts.py",
        "middleware.py",
        "openapi.json",
        "runtime.py",
        "schemas.py",
        "serializers/__init__.py",
        "urls.py",
        "viewsets/__init__.py",
    },
)
#: Базовый набор foodgram: ядро + модули сериализаторов и ViewSet'ов;
#: query-сериализаторы и модуль common появляются вместе со списками
#: и конвертом пагинации. У синтетических спек свой набор модулей
#: (модуль сериализаторов выводится по префиксам имени схемы).
BASE_FILES: frozenset[str] = CORE_FILES | {
    "serializers/auth.py",
    "serializers/common.py",
    "serializers/mailings.py",
    "serializers/queries.py",
    "serializers/recipes.py",
    "serializers/uploads.py",
    "serializers/users.py",
    "viewsets/auth.py",
    "viewsets/catalog.py",
    "viewsets/mailings.py",
    "viewsets/recipes.py",
    "viewsets/subscriptions.py",
    "viewsets/uploads.py",
    "viewsets/users.py",
}
EXPECTED_FILES: dict[str, frozenset[str]] = {
    REAL_CASE: BASE_FILES,
    "nullable_union": CORE_FILES
    | {
        "serializers/users.py",
        "viewsets/widgets.py",
    },
    "enum_literal": CORE_FILES
    | {
        "serializers/queries.py",
        "serializers/users.py",
        "viewsets/events.py",
    },
    "nested_arrays_meta": CORE_FILES
    | {
        "serializers/users.py",
        "viewsets/matrices.py",
    },
    "pagination_envelope": CORE_FILES
    | {
        "serializers/common.py",
        "serializers/queries.py",
        "serializers/users.py",
        "viewsets/widgets.py",
    },
    "raw_text_response": CORE_FILES | {"viewsets/notes.py"},
    "binary_file": CORE_FILES
    | {
        "binary_protocol.py",
        "viewsets/reports.py",
    },
    "webhooks_empty": CORE_FILES
    | {
        "serializers/users.py",
        "viewsets/pings.py",
    },
    "webhooks_events": CORE_FILES
    | {
        "serializers/users.py",
        "viewsets/orders.py",
        "webhooks.py",
    },
}


def _golden_dir(case: str) -> Path:
    """Директория фикстур кейса: real_spec или synthetic/<name>."""
    if case == REAL_CASE:
        return GOLDENS_DIR / REAL_CASE
    return GOLDENS_DIR / "synthetic" / case


def _golden_file_name(generated_name: str) -> str:
    """Имя фикстуры сгенерированного файла: actor.py -> actor.py.txt."""
    return f"{generated_name}.txt"


def _case_config(case: str, workspace: Path) -> CodegenConfig:
    """CodegenConfig кейса поверх боевого CONFIG; out_dir - временный."""
    out_dir = workspace / "out"
    out_dir.mkdir()
    if case == REAL_CASE:
        return replace(CONFIG, out_dir=out_dir)
    services_dir = workspace / "services"
    services_dir.mkdir()
    # Посторонний сервис: glob обязан что-то найти, а его методы (имена
    # заведомо не совпадают ни с одним operationId спеки) на вывод не
    # влияют - операции синтезируются из спеки.
    (services_dir / "unrelated_service.py").write_text(
        "class UnrelatedService:\n"
        "    def totally_unrelated_probe_op(self) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )
    return replace(
        CONFIG,
        cwd=workspace,
        spec_path=SYNTHETIC_SPECS_DIR / f"{case}.yaml",
        services_glob="services/*.py",
        out_dir=out_dir,
    )


def _generate_to_workspace(case: str, workspace: Path) -> Path:
    """Полный процесс генерации кейса; возвращает out_dir."""
    config = _case_config(case, workspace)
    generate(config)
    out_dir = config.out_dir
    written = {
        str(path.relative_to(out_dir)).replace(os.sep, "/")
        for path in out_dir.rglob("*")
        if path.is_file()
    }
    assert written == set(EXPECTED_FILES[case]), (
        f"Набор сгенерированных файлов изменился: {sorted(written)}"
        f" вместо {sorted(EXPECTED_FILES[case])} - обновите EXPECTED_FILES"
        " и перегенерируйте фикстуры (UPDATE_GOLDENS=1)"
    )
    return out_dir


def _normalize_newlines(raw: bytes) -> bytes:
    """Единственная нормализация - переводы строк (CR LF -> LF).

    write_generated пишет файлы текстом, то есть с os.linesep (CRLF на
    Windows), а git хранит текст в LF (``* text=auto``). Чтобы фикстуры
    не зависели от платформы, сравнение и запись идут по LF-байтам.
    """
    return raw.replace(b"\r\n", b"\n")


def _read_golden(golden_file: Path) -> bytes:
    """Читает фикстуру; отсутствие файла - ошибка с подсказкой."""
    if not golden_file.exists():
        pytest.fail(
            f"{golden_file}: нет фикстуры - перегенерируйте с"
            " UPDATE_GOLDENS=1",
        )
    return golden_file.read_bytes()


def _mismatch_details(actual: bytes, expected: bytes) -> str:
    """Счётчик расходящихся строк и первая отличившаяся строка."""
    got_lines = actual.decode(
        "utf-8",
        errors="replace",
    ).splitlines(keepends=True)
    want_lines = expected.decode(
        "utf-8",
        errors="replace",
    ).splitlines(keepends=True)
    pairs = list(zip_longest(got_lines, want_lines))
    total = sum(1 for got, want in pairs if got != want)
    first: tuple[int, str | None, str | None] | None = None
    for line_no, (got, want) in enumerate(pairs, start=1):
        if got != want:
            first = (line_no, want, got)
            break
    if first is None:
        return (
            f"текст строк совпадает, а байты нет ({len(actual)} против"
            f" {len(expected)} байт)"
        )
    line_no, want, got = first
    return (
        f"расходится строк: {total}; первая - строка {line_no}:"
        f" ожидалось {want!r}, получено {got!r}"
    )


def _assert_matches_goldens(
    out_dir: Path, golden_dir: Path, case: str
) -> None:
    """Сверяет каждый сгенерированный файл кейса с фикстурой."""
    for file_name in sorted(EXPECTED_FILES[case]):
        actual = _normalize_newlines((out_dir / file_name).read_bytes())
        golden_file = golden_dir / _golden_file_name(file_name)
        expected = _normalize_newlines(_read_golden(golden_file))
        assert actual == expected, (
            f"{file_name}: вывод отличается от фикстуры"
            f" ({golden_file}): {_mismatch_details(actual, expected)}"
        )


def _write_goldens(out_dir: Path, golden_dir: Path, case: str) -> None:
    """Перезаписывает фикстуры актуальным выводом (UPDATE_GOLDENS=1)."""
    if golden_dir.exists():
        shutil.rmtree(golden_dir)
    golden_dir.mkdir(parents=True)
    for file_name in sorted(EXPECTED_FILES[case]):
        raw = (out_dir / file_name).read_bytes()
        golden_file = golden_dir / _golden_file_name(file_name)
        golden_file.parent.mkdir(parents=True, exist_ok=True)
        golden_file.write_bytes(_normalize_newlines(raw))


@pytest.mark.parametrize("case", [REAL_CASE, *SYNTHETIC_CASES])
def test_codegen_golden(case: str) -> None:
    """Вывод кодогенератора кейса байт-в-байт совпадает с фикстурой."""
    with TemporaryDirectory(dir=TESTS_DIR) as tmp_dir:
        workspace = Path(tmp_dir)
        out_dir = _generate_to_workspace(case, workspace)
        golden_dir = _golden_dir(case)
        if UPDATE_GOLDENS:
            _write_goldens(out_dir, golden_dir, case)
        else:
            _assert_matches_goldens(out_dir, golden_dir, case)
