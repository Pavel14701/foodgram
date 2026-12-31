"""Маппинг JSON Schema -> Python: типы и констрейнты (универсальный модуль).

``py_type`` - тип-аннотация по схеме ($ref -> имя, enum -> Literal,
union из type-списка / anyOf / oneOf, массивы с констрейнтами на элементах);
``annotated_type`` - тип с ``msgspec.Meta`` (корректно ставит Meta внутрь
``T | None`` и на ветки union'а); ``meta_kwargs`` - аргументы ``msgspec.Meta``.
Неподдерживаемые ключи JSON Schema (allOf/not/patternProperties) или
неоднозначные для msgspec union'ы - ошибка генерации, не тихий пропуск.
"""

import re
from typing import Any, TypeAlias, TypeIs

from contract_codegen.universal.spec import resolve_ref

NumericConstants: TypeAlias = dict[str, int | float | str]

UNSUPPORTED_KEYS: frozenset[str] = frozenset(
    {"allOf", "not", "patternProperties"},
)

_PRIMITIVE_TYPES: dict[str, str] = {
    "string": "str",
    "integer": "int",
    "number": "float",
    "boolean": "bool",
    "object": "dict[str, Any]",
    "null": "None",
}

_FORMATS: dict[tuple[str, str], str] = {
    ("string", "binary"): "bytes",
    ("string", "byte"): "bytes",
    ("string", "date-time"): "datetime.datetime",
    ("string", "date"): "datetime.date",
    ("string", "time"): "datetime.time",
    ("string", "duration"): "datetime.timedelta",
    ("string", "uuid"): "uuid.UUID",
    ("number", "decimal"): "decimal.Decimal",
}

_META_KEYS: tuple[tuple[str, str], ...] = (
    ("minimum", "ge"),
    ("maximum", "le"),
    ("minLength", "min_length"),
    ("maxLength", "max_length"),
    ("minItems", "min_length"),
    ("maxItems", "max_length"),
)

_MAX_INLINE_PATTERN = 50


def _unwrap_annotated(type_expr: str) -> str:
    if type_expr.startswith("Annotated[") and type_expr.endswith("]"):
        inner = type_expr.removeprefix("Annotated[").removesuffix("]")
        return inner.split(",", 1)[0].strip()
    return type_expr


def _validate_union_members(members: list[str], where: str) -> None:
    """Проверяет, что ветки union'а однозначно декодируются msgspec."""
    non_null = [_unwrap_annotated(m) for m in members if m != "None"]
    if {"int", "float"}.issubset(non_null):
        msg = f"{where}: union int | float неоднозначен для msgspec"
        raise ValueError(msg)
    struct_members = [
        m for m in non_null if m[:1].isupper() and not m.startswith("Literal[")
    ]
    if len(struct_members) > 1:
        msg = (
            f"{where}: union нескольких Struct ({' | '.join(struct_members)}) "
            "не поддерживается msgspec без tag/discriminator"
        )
        raise ValueError(msg)
    if struct_members and any(m.startswith("dict[") for m in non_null):
        msg = f"{where}: union dict и Struct неоднозначен для msgspec"
        raise ValueError(msg)


def _is_schema_node(value: object) -> TypeIs[dict[str, Any]]:
    """Сужает Any-ноду схемы до словаря (для рекурсивного обхода)."""
    return isinstance(value, dict)


def assert_supported(schema: dict[str, Any], where: str) -> None:
    """Рекурсивно проверяет схему на неподдерживаемые ключи."""
    if found := UNSUPPORTED_KEYS & schema.keys():
        msg = f"{where}: спека использует неподдерживаемое: {sorted(found)}"
        raise ValueError(msg)
    for key in ("properties", "items", "additionalProperties"):
        nested: dict[str, Any] | None = schema.get(key)
        if not isinstance(nested, dict):
            continue
        children = nested.values() if key == "properties" else [nested]
        for child in children:
            if _is_schema_node(child):
                assert_supported(child, where)
    for key in ("anyOf", "oneOf"):
        variants: list[Any] | None = schema.get(key)
        if not isinstance(variants, list):
            continue
        for variant in variants:
            if _is_schema_node(variant):
                assert_supported(variant, where)


def _union_from_variants(
    spec: dict[str, Any],
    variants: list[dict[str, Any]],
    union_key: str,
    *,
    where: str,
    constants: NumericConstants | None,
) -> str:
    if not variants:
        msg = f"{where}: пустой {union_key}"
        raise ValueError(msg)
    parts: list[str] = []
    for idx, variant in enumerate(variants):
        member = annotated_type(
            spec,
            variant,
            where=f"{where}_v{idx}",
            constants=constants,
        )
        if member not in parts:
            parts.append(member)
    _validate_union_members(parts, where)
    return " | ".join(parts)


def _union_from_type_list(
    spec: dict[str, Any],
    schema: dict[str, Any],
    *,
    where: str,
    constants: NumericConstants | None,
) -> str:
    json_type: list[str] = schema["type"]
    parts: list[str] = []
    for item in json_type:
        if item == "null":
            continue
        member = py_type(
            spec,
            {**schema, "type": item},
            where=where,
            constants=constants,
        )
        if member not in parts:
            parts.append(member)
    if "null" in json_type:
        parts.append("None")
    _validate_union_members(parts, where)
    return " | ".join(parts) if parts else "None"


def _resolved_py_type(
    spec: dict[str, Any],
    schema: dict[str, Any],
    *,
    where: str,
    constants: NumericConstants | None,
) -> str:
    for union_key in ("anyOf", "oneOf"):
        if union_key in schema:
            return _union_from_variants(
                spec,
                schema[union_key],
                union_key,
                where=where,
                constants=constants,
            )
    if "enum" in schema:
        literals = ", ".join(repr(value) for value in schema["enum"])
        return f"Literal[{literals}]"
    json_type = schema.get("type")
    if isinstance(json_type, list):
        return _union_from_type_list(
            spec,
            schema,
            where=where,
            constants=constants,
        )
    if json_type == "array":
        inner_item = item_type(
            spec,
            schema,
            where=where,
            constants=constants,
        )
        return f"list[{inner_item}]"
    fmt = schema.get("format")
    if (
        isinstance(json_type, str)
        and isinstance(fmt, str)
        and (mapped := _FORMATS.get((json_type, fmt)))
    ):
        return mapped
    known = None
    if isinstance(json_type, str):
        known = _PRIMITIVE_TYPES.get(json_type)
    if known is None:
        msg = (
            f"{where}: неподдерживаемый JSON-тип {json_type!r} — ожидались "
            f"{sorted(_PRIMITIVE_TYPES)} или один из format-маппингов"
        )
        raise ValueError(msg)
    return known


def py_type(
    spec: dict[str, Any],
    schema: dict[str, Any],
    *,
    where: str = "items",
    constants: NumericConstants | None = None,
) -> str:
    """Schema -> строка типа Python; $ref -> имя схемы."""
    if "$ref" in schema:
        ref_name: str = schema["$ref"].split("/")[-1]
        return ref_name
    return _resolved_py_type(
        spec,
        resolve_ref(spec, schema),
        where=where,
        constants=constants,
    )


def annotated_type(
    spec: dict[str, Any],
    schema: dict[str, Any],
    *,
    where: str = "schema",
    constants: NumericConstants | None = None,
) -> str:
    """py_type + msgspec.Meta (корректно ставит Meta внутрь T | None)."""
    raw = py_type(spec, schema, where=where, constants=constants)
    resolved = resolve_ref(spec, schema)
    meta = meta_kwargs(resolved, where=where, constants=constants)
    if not meta:
        return raw
    meta_str = f"msgspec.Meta({', '.join(meta)})"
    if raw.endswith(" | None") and raw.count(" | ") == 1:
        inner = raw.removesuffix(" | None")
        return f"Annotated[{inner}, {meta_str}] | None"
    if " | " in raw:
        return raw
    return f"Annotated[{raw}, {meta_str}]"


def item_type(
    spec: dict[str, Any],
    schema: dict[str, Any],
    *,
    where: str = "items",
    constants: NumericConstants | None = None,
) -> str:
    """Тип элементов массива; констрейнты items -> Annotated[..., Meta]."""
    items = schema.get("items", {})
    return annotated_type(
        spec,
        items,
        where=f"{where}_item",
        constants=constants,
    )


def _const_ident(prefix: str, value: int | float) -> str:
    raw = f"_{prefix}_{value}".upper().replace("-", "NEG_").replace(".", "_")
    return "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in raw)


def pattern_expr(
    pattern: str,
    where: str,
    constants: NumericConstants | None,
) -> str:
    """Выражение pattern: инлайн-литерал или имя модульной константы."""
    compiled = valid_pattern(pattern, where)
    if constants is None or len(compiled) <= _MAX_INLINE_PATTERN:
        return repr(compiled)
    name = "".join(
        ch if ch.isalnum() or ch == "_" else "_"
        for ch in f"_{where}_PATTERN".upper()
    )
    constants[name] = compiled
    return name


def meta_kwargs(
    schema: dict[str, Any],
    *,
    where: str = "schema",
    constants: NumericConstants | None = None,
) -> list[str]:
    """Собирает аргументы msgspec.Meta(...) из констрейнтов."""
    parts: list[str] = []
    for key, arg in _META_KEYS:
        if key not in schema:
            continue
        value = schema[key]
        if (
            constants is not None
            and not isinstance(value, bool)
            and isinstance(value, int | float)
        ):
            name = _const_ident(f"{where}_{arg}", value)
            constants[name] = value
            parts.append(f"{arg}={name}")
        else:
            parts.append(f"{arg}={value}")
    if "pattern" in schema:
        expr = pattern_expr(schema["pattern"], where, constants)
        parts.append(f"pattern={expr}")
    return parts


def valid_pattern(pattern: str, where: str) -> str:
    """Валидирует pattern компиляцией; двойной backslash разэскейпится раз."""
    candidates = [pattern]
    if chr(92) * 2 in pattern:
        candidates.append(pattern.replace(chr(92) * 2, chr(92)))
    for candidate in candidates:
        try:
            re.compile(candidate)
        except re.error:
            continue
        return candidate
    msg = (
        f"{where}: pattern не компилируется ни в исходном виде,"
        f" ни после разэскейпа: {pattern!r}"
    )
    raise ValueError(msg)
