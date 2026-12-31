"""Чтение OpenAPI-спеки и базовые операции над ней (универсальный модуль).

Ничего не знает ни о фреймворке, ни о проекте: пути, $ref, security,
параметры операций. Конвенция auth (пустой security - публичный,
``[{}, {tokenAuth}]`` - опциональный) задокументирована в контракте
foodgram; при другом контракте правится только :func:`auth_mode`.
"""

from pathlib import Path
from typing import Any, cast

import msgspec

from contract_codegen.universal.naming import snake_case

HTTP_METHODS: frozenset[str] = frozenset(
    {"get", "post", "put", "patch", "delete"},
)

AUTH_REQUIRED: str = "required"
AUTH_OPTIONAL: str = "optional"
AUTH_PUBLIC: str = "public"


def load_spec(spec_path: Path) -> dict[str, Any]:
    """Читает и декодирует YAML-спеку."""
    return msgspec.yaml.decode(
        spec_path.read_bytes(),
        type=dict[str, Any],
        strict=False,
    )


def resolve_ref(spec: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    """Резолвит $ref до плоского dict (любой #/components/... путь)."""
    current: Any = spec
    for part in node.get("$ref", "").removeprefix("#/").split("/"):
        if not part:
            return node
        current = current[part]
    return cast("dict[str, Any]", current)


def auth_mode(op: dict[str, Any]) -> str:
    """Пустой security - public; с пустым dict - optional; иначе required."""
    security = op.get("security", [])
    if not security:
        return AUTH_PUBLIC
    return (
        AUTH_OPTIONAL
        if any(not entry for entry in security)
        else AUTH_REQUIRED
    )


def op_parameters(
    spec: dict[str, Any],
    path_item: dict[str, Any],
    op: dict[str, Any],
) -> list[dict[str, Any]]:
    """Параметры операции: path-level + op-level, с разрезолвленными $ref."""
    raw = [*path_item.get("parameters", []), *op.get("parameters", [])]
    return [resolve_ref(spec, parameter) for parameter in raw]


def header_token_scheme(spec: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Единственная apiKey-in-header схема из securitySchemes.

    Возвращает (имя схемы, схема); header-имя токена - ``scheme["name"]``.
    Ноль схем, лишние схемы другого типа - ошибка: auth-синглтоны генерируются
    строго из того, что заявлено контрактом.
    """
    schemes: dict[str, Any] = spec.get("components", {}).get(
        "securitySchemes", {}
    )
    matches = [
        (name, scheme)
        for name, scheme in schemes.items()
        if scheme.get("type") == "apiKey" and scheme.get("in") == "header"
    ]
    if len(matches) != 1:
        msg = (
            "Ожидалась ровно одна apiKey/in=header схема,"
            f" в спеке: {sorted(schemes)}"
        )
        raise ValueError(msg)
    return matches[0]


def auth_singleton_names(scheme_name: str) -> tuple[str, str]:
    """Имена auth-синглтонов: tokenAuth -> token_auth_required/optional."""
    base = snake_case(scheme_name)
    names = (f"{base}_required", f"{base}_optional")
    if bad := [name for name in names if not name.isidentifier()]:
        msg = (
            f"Имя security-схемы {scheme_name!r} не даёт валидный"
            f" идентификатор {bad[0]!r}"
        )
        raise ValueError(msg)
    return names
