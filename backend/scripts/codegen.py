"""Шим совместимости: кодогенератор переехал в пакет dmr-codegen.

Вся реализация живёт в tools/codegen (uv-workspace пакет dmr_codegen);
здесь только делегирование, чтобы ``python -m scripts.codegen``
продолжал работать (CI backend.yml и документация). Канонический вход —
консольный скрипт ``foodgram-codegen`` (backend pyproject
[project.scripts]) или ``python -m dmr_codegen.foodgram.entry``.
"""

from dmr_codegen.foodgram.entry import main

if __name__ == "__main__":
    main()
