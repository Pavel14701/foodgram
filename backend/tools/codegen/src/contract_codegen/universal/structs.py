"""Эмиттер полей и классов msgspec.Struct (универсальный msgspec-слой).

Не знает ни DMR, ни проекта: превращает схемы/параметры из спеки в
строки-поля и @final-классы.
"""

import json
from typing import Any

from contract_codegen.universal.pymap import (
    NumericConstants,
    annotated_type,
    py_type,
)
from contract_codegen.universal.spec import resolve_ref

_PATTERN_CHUNK = 50


def json_dumps(value: Any) -> str:
    r"""Компактный json для вставки в код (юникод - как есть, не \uXXXX).

    ``ensure_ascii=False``: русские описания из спеки (например,
    description заголовка WWW-Authenticate) попадают в сгенерированный
    код читаемым текстом - файл и так пишется в UTF-8.
    """
    return json.dumps(value, ensure_ascii=False)


def default_expr(
    owner: str,
    field_name: str,
    value: Any,
    constants: NumericConstants | None,
) -> str:
    """Выражение default; числа при constants выносятся в Final-константы."""
    if (
        constants is None
        or isinstance(value, bool)
        or not isinstance(value, int | float)
    ):
        return repr(value)
    raw = f"_DEFAULT_{owner}_{field_name}".upper()
    const_name = "".join(
        ch if ch.isalnum() or ch == "_" else "_" for ch in raw
    )
    constants[const_name] = value
    return const_name


def _format_const_value(value: int | float | str) -> str:
    if not isinstance(value, str) or len(value) <= _PATTERN_CHUNK:
        return repr(value)
    chunks: list[str] = []
    for offset in range(0, len(value), _PATTERN_CHUNK):
        stop = offset + _PATTERN_CHUNK
        chunks.append(repr(value[offset:stop]))
    inner = "\n".join(f"    {chunk}" for chunk in chunks)
    return f"(\n{inner}\n)"


def format_constants(constants: NumericConstants) -> str:
    """Блок модульных Final-констант (пустая строка, если их нет)."""
    if not constants:
        return ""
    lines = [
        f"{name}: Final = {_format_const_value(value)}"
        for name, value in sorted(constants.items())
    ]
    return "\n".join(lines) + "\n\n"


def gen_field(
    spec: dict[str, Any],
    name: str,
    schema: dict[str, Any],
    *,
    required: bool,
    is_input: bool,
    owner: str = "schema",
    constants: NumericConstants | None = None,
) -> str:
    """Одно поле Struct (имя атрибута совпадает с именем в JSON)."""
    where = f"{owner}_{name}"
    # msgspec запрещает Meta(ge/pattern) на union с UnsetType:
    # констрейнты таких полей проверяет сервис
    if required or not is_input:
        raw_type = annotated_type(
            spec,
            schema,
            where=where,
            constants=constants,
        )
    else:
        raw_type = py_type(spec, schema, where=where, constants=constants)

    if required:
        return f"{name}: {raw_type}"
    if is_input:
        return f"{name}: {raw_type} | msgspec.UnsetType = msgspec.UNSET"
    if raw_type.endswith(" | None") or raw_type == "None":
        return f"{name}: {raw_type} = None"
    # Optional не-nullable поле Out-структуры: UNSET, а не None - msgspec
    # пропускает UNSET при encode, поэтому поле отсутствует в JSON
    # (None дал бы "field": null, которого нет в спеке: additionalProperties
    # false и nullable не указан). Meta на таком union запрещён msgspec'ом -
    # берём тип без Meta (констрейнты Out-полей при encode всё равно не
    # проверяются).
    plain_type = py_type(spec, schema, where=where, constants=constants)
    return f"{name}: {plain_type} | msgspec.UnsetType = msgspec.UNSET"


def gen_struct(
    name: str,
    doc: str,
    fields: list[str],
    *,
    bases: str = "msgspec.Struct, frozen=True, forbid_unknown_fields=True",
) -> str:
    """Один @final class со списком полей."""
    lines = [f"    {field.strip()}" for field in fields]
    body = "\n".join(lines) or "    pass"
    return f'@final\nclass {name}({bases}):\n    """{doc}"""\n\n{body}\n'


def _query_field(
    spec: dict[str, Any],
    name: str,
    schema: dict[str, Any],
    *,
    owner: str = "query",
    constants: NumericConstants | None = None,
) -> str:
    where = f"{owner}_{name}"
    raw_type = py_type(spec, schema, where=where, constants=constants)
    if schema.get("type") == "array":
        return f"{name}: {raw_type} = []"
    if "default" in schema:
        typ = annotated_type(
            spec,
            schema,
            where=where,
            constants=constants,
        )
        default = default_expr(owner, name, schema["default"], constants)
        return f"{name}: {typ} = {default}"
    return f"{name}: {raw_type} | msgspec.UnsetType = msgspec.UNSET"


def query_struct_fields(
    spec: dict[str, Any],
    query_params: list[dict[str, Any]],
    *,
    owner: str = "query",
    constants: NumericConstants | None = None,
) -> tuple[list[str], frozenset[str]]:
    """Поля Query-структуры; второй элемент - имена force-list полей."""
    pairs = [(p["name"], resolve_ref(spec, p["schema"])) for p in query_params]
    fields = [
        _query_field(
            spec,
            name,
            schema,
            owner=owner,
            constants=constants,
        )
        for name, schema in pairs
    ]
    force_list = frozenset(
        name for name, schema in pairs if schema.get("type") == "array"
    )
    return fields, force_list


def path_struct_fields(
    spec: dict[str, Any],
    path_params: list[dict[str, Any]],
    *,
    owner: str = "path",
    constants: NumericConstants | None = None,
) -> list[str]:
    """Поля Path-структуры (все обязательные)."""
    return [
        gen_field(
            spec,
            parameter["name"],
            parameter["schema"],
            required=True,
            is_input=False,
            owner=owner,
            constants=constants,
        )
        for parameter in path_params
    ]


def force_list_line(force_list: frozenset[str]) -> str:
    """__dmr_force_list__ ClassVar-строка (первое поле Query-структуры)."""
    members = ", ".join(json_dumps(name) for name in sorted(force_list))
    return (
        f"__dmr_force_list__: ClassVar[frozenset[str]]"
        f" = frozenset({{{members}}})"
    )
