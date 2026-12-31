"""Запись сгенерированных файлов и прогон форматтеров.

Форматтеры запускаются с ``check=True``: ошибка isort/ruff format на
сгенерированном коде - ошибка генерации, а не тихо испорченные файлы.
"""

import shutil
import subprocess
import sys
from pathlib import Path


def write_generated(
    out_dir: Path,
    generated: dict[str, str],
    cwd: Path,
) -> None:
    """Пишет файлы и приводит их к стилю проекта (isort + ruff)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for file_name, content in generated.items():
        target = out_dir / file_name
        # Имена файлов бывают вложенными (serializers/recipes.py):
        # подкаталог создаётся на ходу.
        target.parent.mkdir(parents=True, exist_ok=True)
        # newline="\n": в репозитории файлы с LF, а на Windows текстовый
        # режим записи по умолчанию ставит CRLF, и проверка --check по байтам
        # считает актуальные файлы устаревшими.
        target.write_text(
            content,
            encoding="utf-8",
            newline="\n",
        )
    out_dir_str = str(out_dir)
    subprocess.run(
        [sys.executable, "-m", "isort", "--quiet", out_dir_str],
        check=True,
        cwd=cwd,
    )
    if ruff_bin := shutil.which("ruff"):
        subprocess.run(
            [
                ruff_bin,
                "format",
                "--no-force-exclude",
                "--line-length",
                "79",
                "--quiet",
                out_dir_str,
            ],
            check=True,
            cwd=cwd,
        )
        subprocess.run(
            [
                ruff_bin,
                "check",
                "--no-force-exclude",
                "--fix",
                # --exit-zero остаётся намеренно: этот прогон нужен
                # только ради автофиксов (unused-import F401, UP и т.п.).
                # Сгенерированный код закономерно нарушает часть линта
                # (A002/PLR и подобное) - это не ошибка генерации, а
                # свойство эмиттера; превращать остаточные нарушения в
                # падение генерации нельзя, поэтому важна только
                # безошибочность самих фиксов (check=True на процессе).
                "--exit-zero",
                "--quiet",
                out_dir_str,
            ],
            check=True,
            cwd=cwd,
        )
