"""Отдача OpenAPI-контракта: сгенерированная копия бандла спеки.

/api/docs/openapi.json/ отдаёт api/generated/openapi.json - тот же
бандл postman/specs/openapi.yaml, из которого собраны транспорт
(codegen) и Postman-коллекция: schemathesis проверяет ответы ровно
против контракта, а не против саморендера кода. Доступ - staff_docs
(открыто при DEBUG, иначе staff по сессии или токену).
"""

from pathlib import Path
from typing import Final

from django.http import HttpRequest, HttpResponse

_SPEC_PATH: Final[Path] = (
    Path(__file__).resolve().parent / "generated" / "openapi.json"
)


def openapi_json(request: HttpRequest) -> HttpResponse:
    """Контракт API в формате OpenAPI 3.1 (JSON)."""
    del request
    return HttpResponse(
        _SPEC_PATH.read_bytes(), content_type="application/json"
    )
