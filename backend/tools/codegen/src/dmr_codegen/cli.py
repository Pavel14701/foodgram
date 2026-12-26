"""CLI-обёртка движка кодогенерации (``[project.scripts] dmr-codegen``).

Слой-агрегатор: движок (dmr.engine) требует готовый CodegenConfig,
консольному скрипту его нечем задать, поэтому без явного конфига берём
проектный CONFIG из слоя foodgram — единственная уступка cli проектному
слою, чтобы ``dmr-codegen`` работал без аргументов. Другой проект
передаёт свой конфиг: ``main(my_config)`` или ``main(my_config, argv)``.
"""

import argparse
from collections.abc import Sequence

from dmr_codegen.dmr.engine import generate
from dmr_codegen.universal.render import CodegenConfig


def main(
    config: CodegenConfig | None = None,
    argv: Sequence[str] | None = None,
) -> None:
    """CLI-обёртка: запускает генерацию (или сверку при ``--check``)."""
    if config is None:
        from dmr_codegen.foodgram.entry import CONFIG

        config = CONFIG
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
