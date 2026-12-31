"""Рендерер бинарных ответов контракта (application/pdf).

Бинарный эндпоинт (выгрузка списка покупок) объявляет в спеке ответ
application/pdf, поэтому DRF-согласование содержимого должно принимать
Accept: application/pdf - этим занимается сгенерированный подкласс
BinaryRenderer в viewsets (renderer_classes у @action).
"""

import json
from collections.abc import Mapping
from typing import Any

from rest_framework.renderers import BaseRenderer


class BinaryRenderer(BaseRenderer):
    """Отдаёт bytes как есть; ErrorModel-словари рендерит в JSON-байты.

    Ошибки на бинарном эндпоинте (401 без токена и т.п.) рендерятся тем
    же рендерером: тело - ErrorModel JSON, а Content-Type остаётся
    бинарным (application/pdf), как объявлено в контракте.
    """

    media_type = "application/pdf"
    format = "pdf"

    def render(
        self,
        data: object,
        accepted_media_type: str | None = None,
        renderer_context: Mapping[str, Any] | None = None,
    ) -> bytes:
        """Байты отдаются как есть; dict/list рендерится в JSON."""
        del accepted_media_type, renderer_context
        if isinstance(data, bytes):
            return data
        if isinstance(data, dict | list):
            return json.dumps(data, ensure_ascii=False).encode("utf-8")
        return str(data or "").encode("utf-8")
