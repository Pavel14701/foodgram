"""Типы конфигурации кодогена и автоматический вывод skip-схем."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeIs

_PAGINATION_KEYS: frozenset[str] = frozenset(
    {"count", "num_pages", "per_page", "page"},
)
BASE_SKIP_SCHEMAS: frozenset[str] = frozenset(
    {
        "ErrorModel",
        "ErrorDetail",
    },
)


@dataclass(frozen=True)
class RenderConfig:
    """Строки, зависящие от проекта: литералы и пути импортов."""

    file_header: str
    token_prefix: str
    auth_token_attr: str
    generated_package: str
    schemas_module: str
    contracts_module: str
    runtime_module: str
    actor_module: str
    auth_infra_module: str
    token_auth_module: str
    serialization_module: str
    pagination_module: str
    views_module: str
    resolve_module: str
    content_disposition: str
    #: Префикс имени схемы -> модуль serializers/ (самое длинное
    #: совпадение побеждает; пустой префикс - модуль по умолчанию).
    serializer_modules: Mapping[str, str]
    #: Тег -> модуль viewsets/ (пустой тег невозможен; по умолчанию
    #: snake_case тега).
    viewset_modules: Mapping[str, str]


@dataclass(frozen=True)
class CodegenConfig:
    """Пути и проектные параметры одного запуска кодогенератора."""

    cwd: Path
    spec_path: Path
    #: Glob-шаблон исходников сервисов относительно ``cwd``: один проект
    #: может раскладывать сервисы по доменным приложениям
    #: (``apps/*/services/*.py``), поэтому вместо одной директории -
    #: шаблон; ноль совпадений - громкая ошибка (см. engine).
    services_glob: str
    out_dir: Path
    render: RenderConfig


def _is_spec_dict(value: object) -> TypeIs[dict[str, Any]]:
    """Сужает Any-ноду спеки до словаря (для обхода JSON-схем)."""
    return isinstance(value, dict)


def _is_paginated_envelope(schema: object) -> bool:
    """Проверяет, соответствует ли схема конверту пагинации контракта."""
    if not _is_spec_dict(schema):
        return False
    props = schema.get("properties")
    if not _is_spec_dict(props) or not _PAGINATION_KEYS.issubset(props):
        return False
    page = props.get("page")
    if not _is_spec_dict(page):
        return False
    page_props = page.get("properties")
    if not _is_spec_dict(page_props):
        return False
    return "number" in page_props and "object_list" in page_props


def derive_skip_schemas(spec: dict[str, Any]) -> frozenset[str]:
    """Выводит пропускаемые схемы: базовые ошибки + конверты пагинации."""
    schemas: dict[str, Any] = spec.get("components", {}).get("schemas", {})
    paginated = {
        name
        for name, schema in schemas.items()
        if _is_paginated_envelope(schema)
    }
    return BASE_SKIP_SCHEMAS | paginated
