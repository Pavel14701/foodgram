"""CLI генератора коллекции: запись или сверка (--check) без записи.

Запуск:
    python -m scripts.postman_collection          # записать коллекцию
    python -m scripts.postman_collection --check  # сверить без записи

Код возврата: 0 - записано или совпадает, 1 - расхождение или ошибка.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from scripts.postman_collection.building import build_collection
from scripts.postman_collection.constants import (
    COLLECTION_DIR,
    GenerationError,
)
from scripts.postman_collection.writer import (
    _relative,
    check_collection,
    write_collection,
)

logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа CLI: запись или проверка; возвращает код возврата."""
    parser = argparse.ArgumentParser(
        description=(
            "Генерирует postman/collections/foodgram из"
            " postman/specs/openapi.yaml"
        ),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="не писать файлы, только сверить с закоммиченными (для CI)",
    )
    args = parser.parse_args(argv)
    try:
        files = build_collection()
    except (GenerationError, OSError) as exc:
        logger.error("Ошибка генерации коллекции: %s", exc)
        return 1
    if args.check:
        summary = check_collection(files)
        if summary is None:
            logger.info(
                "Коллекция postman/collections/foodgram актуальна"
                " (совпадает с контрактом)"
            )
            return 0
        logger.error("%s", summary)
        return 1
    try:
        written = write_collection(files)
    except OSError as exc:
        logger.error("Не удалось записать коллекцию: %s", exc)
        return 1
    logger.info(
        "Коллекция записана: %s (%s файлов)",
        _relative(COLLECTION_DIR),
        written,
    )
    return 0


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, stream=sys.stdout, format="%(message)s"
    )
    sys.exit(main())
