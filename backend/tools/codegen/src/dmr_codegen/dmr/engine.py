"""Движок кодогенерации: спека + сервисы -> словарь файлов api/generated.

Слой dmr: знает конвенции django-modern-rest и структуру вывода, но не
знает конкретного проекта - пути и строки проекта приходят в
CodegenConfig (см. dmr_codegen.foodgram.entry).
"""

import argparse
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory

from dmr_codegen.dmr.emit_auth import gen_auth
from dmr_codegen.dmr.emit_binary import gen_binary_py
from dmr_codegen.dmr.emit_contracts import gen_contracts
from dmr_codegen.dmr.emit_controllers import gen_controllers
from dmr_codegen.dmr.emit_schemas import gen_schemas
from dmr_codegen.dmr.emit_templates import (
    gen_actor,
    gen_middleware,
    gen_runtime,
)
from dmr_codegen.dmr.emit_urls import gen_urls
from dmr_codegen.dmr.emit_webhooks import gen_webhooks
from dmr_codegen.dmr.operations import derive_operations
from dmr_codegen.universal.introspect import collect_service_methods
from dmr_codegen.universal.output import write_generated
from dmr_codegen.universal.render import CodegenConfig, derive_skip_schemas
from dmr_codegen.universal.spec import header_token_scheme, load_spec


def resolve_service_files(config: CodegenConfig) -> list[Path]:
    """Разворачивает glob сервисов; ноль совпадений - громкая ошибка.

    ``services_glob`` - шаблон относительно ``cwd`` (проект может
    раскладывать доменную логику по приложениям: ``src/*/logic.py``).
    ``__init__.py`` не считается сервисом; сортировка - для
    детерминизма обхода.
    """
    matched = sorted(
        path
        for path in config.cwd.glob(config.services_glob)
        if path.is_file() and path.stem != "__init__"
    )
    if not matched:
        msg = (
            f"Glob сервисов {config.services_glob!r} от cwd={config.cwd}"
            " не нашёл ни одного файла — опечатка в CodegenConfig или"
            " сервисы ещё не разложены"
        )
        raise SystemExit(msg)
    return matched


def build_artifacts(config: CodegenConfig) -> dict[str, str]:
    """Собирает словарь {имя_файла: содержимое} по переданному конфигу.

    Эмиттер может вернуть ``None`` - файл не создаётся вовсе (например,
    пустые реестры binary-каналов/webhooks никем не потребляются).
    """
    if not config.spec_path.exists():
        msg = f"Не найден путь из CodegenConfig: {config.spec_path}"
        raise SystemExit(msg)
    spec = load_spec(config.spec_path)
    skip_schemas = derive_skip_schemas(spec)
    methods = collect_service_methods(resolve_service_files(config))
    operations = derive_operations(spec, methods, skip_schemas)
    scheme_name, scheme = header_token_scheme(spec)
    render = config.render
    candidates: dict[str, str | None] = {
        "actor.py": gen_actor(render),
        "auth.py": gen_auth(render, scheme_name, str(scheme["name"])),
        "binary_protocol.py": gen_binary_py(spec, render),
        "middleware.py": gen_middleware(render),
        "schemas.py": gen_schemas(spec, skip_schemas, render.file_header),
        "contracts.py": gen_contracts(spec, render, operations),
        "controllers.py": gen_controllers(spec, render, operations),
        "runtime.py": gen_runtime(render),
        "urls.py": gen_urls(operations, render),
        "webhooks.py": gen_webhooks(spec, render),
    }
    return {
        name: content
        for name, content in candidates.items()
        if content is not None
    }


def _find_stale_files(
    out_dir: Path,
    expected_dir: Path,
    names: list[str],
) -> list[str]:
    return [
        name
        for name in names
        if not (out_dir / name).exists()
        or (out_dir / name).read_bytes() != (expected_dir / name).read_bytes()
    ]


def generate(config: CodegenConfig, *, check: bool = False) -> list[str]:
    """Запускает генерацию (или сверку при check=True) по CodegenConfig."""
    artifacts = build_artifacts(config)
    names = list(artifacts)
    if check:
        with TemporaryDirectory(dir=config.out_dir.parent) as tmp_dir:
            tmp_path = Path(tmp_dir)
            write_generated(tmp_path, artifacts, cwd=config.cwd)
            stale = _find_stale_files(config.out_dir, tmp_path, names)
        if stale:
            msg = f"Сгенерированные файлы устарели: {', '.join(stale)}"
            raise SystemExit(msg)
        return names

    (config.out_dir / "ports.py").unlink(missing_ok=True)
    write_generated(config.out_dir, artifacts, cwd=config.cwd)
    return names


def main(
    config: CodegenConfig,
    argv: Sequence[str] | None = None,
) -> None:
    """CLI-обёртка: принимает готовый CodegenConfig."""
    parser = argparse.ArgumentParser(
        description="Генерация api/generated из OpenAPI-спеки.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Проверить актуальность файлов без перезаписи.",
    )
    args = parser.parse_args(argv)
    written = generate(config, check=bool(args.check))
    print("dmr-codegen:", ", ".join(written))
