"""Эмиттер openapi.json: компактный JSON-рендер бандла спеки.

Бандл postman/specs/openapi.yaml - единственный источник контракта;
его JSON-копия отдаётся как /api/docs/openapi.json/ (api/docs.py за
staff_docs), поэтому schemathesis проверяет ответы ровно против
контракта, а не против саморендера кода. Вывод - одна строка
(separators без пробелов, юникод как есть): артефакт детерминирован и
не создаёт многострочных файлов.
"""

import json
from typing import Any


def gen_openapi(spec: dict[str, Any]) -> str:
    """Содержимое api/generated/openapi.json (одна строка JSON)."""
    return json.dumps(
        spec,
        ensure_ascii=False,
        separators=(",", ":"),
    )
