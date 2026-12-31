"""Шим совместимости: кодогенератор переехал в пакет contract-codegen.

Вся реализация живёт в tools/codegen (uv-workspace пакет contract_codegen);
здесь только делегирование, чтобы ``python -m scripts.codegen``
продолжал работать (CI backend.yml и документация). Основной вход -
консольный скрипт ``foodgram-codegen`` (backend pyproject
[project.scripts]) или ``python -m contract_codegen.foodgram.entry``.
"""

from contract_codegen.foodgram.entry import main

if __name__ == "__main__":
    main()
