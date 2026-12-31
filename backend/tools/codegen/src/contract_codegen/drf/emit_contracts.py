"""Эмиттер contracts.py: база, Command-DTO и Protocol-порты.

Generated не импортирует рукописное напрямую. Actor-классы живут в
generated/actor.py (шаблон), ControllerRuntime проверяет их сигнатуры
через `RUNTIME: ControllerRuntime = _Runtime()` в generated/runtime.py.
"""

from typing import Any

from contract_codegen.drf.emit_templates import render_template
from contract_codegen.drf.wiring import WiredCall, WiredParam
from contract_codegen.universal.naming import pascal_camel, snake_case
from contract_codegen.universal.pymap import NumericConstants, py_type
from contract_codegen.universal.render import RenderConfig
from contract_codegen.universal.spec import resolve_ref
from contract_codegen.universal.structs import (
    default_expr,
    force_list_line,
    format_constants,
    gen_struct,
    query_struct_fields,
)

_SCHEMA_TOKEN_EXCLUDE: frozenset[str] = frozenset(
    {
        "Paginated",
        "Literal",
        "None",
        "MissingType",
        "Annotated",
        "Iterator",
        "Any",
    },
)


def _schema_tokens(annotation: str | None) -> set[str]:
    if not annotation:
        return set()
    cleaned = annotation
    for token in ("[", "]", "|", ","):
        cleaned = cleaned.replace(token, " ")
    return {
        part
        for part in cleaned.split()
        if "." not in part
        and part[:1].isupper()
        and part not in _SCHEMA_TOKEN_EXCLUDE
    }


def _param_schema(
    spec: dict[str, Any],
    op: dict[str, Any],
    param: WiredParam,
) -> dict[str, Any]:
    source = op["path_params"] if param.kind == "path" else op["query_params"]
    for raw in source:
        if raw["name"] == param.name:
            return resolve_ref(spec, raw["schema"])
    msg = f"{op['op']}: не найден параметр {param.name!r} ({param.kind})"
    raise ValueError(msg)


def _command_fields(
    spec: dict[str, Any],
    op: dict[str, Any],
    wired: WiredCall,
    *,
    constants: NumericConstants,
) -> tuple[list[str], set[str]]:
    body_schema: dict[str, Any] = (
        spec["components"]["schemas"][op["body"]] if op["body"] else {}
    )
    body_props = body_schema.get("properties", {})
    required_fields: list[str] = []
    optional_fields: list[str] = []
    used_schemas: set[str] = set()

    for param in wired.data_params:
        where = f"{op['op']}_{param.name}"
        if param.kind == "body":
            field_type = py_type(
                spec,
                body_props[param.name],
                where=where,
                constants=constants,
            )
            used_schemas |= _schema_tokens(field_type)
            if param.needs_missing:
                optional_fields.append(
                    f"{param.name}: {field_type} | MissingType = MISSING",
                )
            else:
                required_fields.append(f"{param.name}: {field_type}")
            continue

        schema = _param_schema(spec, op, param)
        field_type = py_type(
            spec,
            schema,
            where=where,
            constants=constants,
        )
        used_schemas |= _schema_tokens(field_type)

        if param.kind == "path":
            required_fields.append(f"{param.name}: {field_type}")
        elif "default" in schema:
            default = default_expr(
                op["op"],
                param.name,
                schema["default"],
                constants,
            )
            optional_fields.append(f"{param.name}: {field_type} = {default}")
        elif schema.get("type") == "array":
            optional_fields.append(f"{param.name}: {field_type} = []")
        else:
            optional_fields.append(
                f"{param.name}: {field_type} | MissingType = MISSING",
            )
    return [*required_fields, *optional_fields], used_schemas


def _foundation_block(render: RenderConfig) -> str:
    """MissingType/MISSING/to_missing + ControllerRuntime (из шаблона)."""
    return render_template("foundation", render)


def _process_op(
    spec: dict[str, Any],
    op: dict[str, Any],
    *,
    constants: NumericConstants,
) -> tuple[str | None, str, set[str]]:
    method_name = snake_case(op["op"])
    returns = op["returns"] or "None"
    used = _schema_tokens(returns)

    wired: WiredCall = op["wired"]
    sig_args: list[str] = []
    if wired.actor == "auth":
        sig_args.append("actor: AuthActor")
    elif wired.actor == "anon":
        sig_args.append("actor: AnonActor")

    cmd_block: str | None = None
    if wired.data_params:
        cmd_name = f"{pascal_camel(op['op'])}Command"
        fields, cmd_used = _command_fields(
            spec,
            op,
            wired,
            constants=constants,
        )
        used |= cmd_used
        fields_body = "\n".join(f"    {line}" for line in fields)
        cmd_block = (
            f"@final\n"
            f"class {cmd_name}(msgspec.Struct, frozen=True, gc=False):\n"
            f'    """Команда сервисного слоя для {op["op"]}."""\n'
            "\n"
            f"{fields_body}\n"
        )
        sig_args.append(f"command: {cmd_name}")

    sig_parts = ["self", *(["*", *sig_args] if sig_args else [])]
    # Тело на отдельной строке: однострочное ``def ...: ...`` и
    # ``) -> тип: ...`` ловят E704 у flake8 платформенной PEP8-проверки
    # (Python 3.9). Докстринг нужен обязательно: голый ``...`` на своей
    # строке ruff format сворачивает обратно на строку def.
    signature = (
        f"    def {method_name}({', '.join(sig_parts)}) -> {returns}:\n"
        f'        """Контракт операции: реализация в {op["service"]}."""\n'
        "        ..."
    )
    return cmd_block, signature, used


def _build_imports(
    render: RenderConfig,
    body: str,
    referenced_schemas: set[str],
    *,
    has_constants: bool,
) -> str:
    stdlib_imports: list[str] = []
    if "Iterator[" in body:
        stdlib_imports.append("from collections.abc import Iterator")
    for mod in ("datetime", "decimal", "uuid"):
        if f"{mod}." in body:
            stdlib_imports.append(f"import {mod}")

    typing_names: list[str] = ["Any", "Protocol"]
    for tok in ("Annotated", "Literal"):
        if f"{tok}[" in body:
            typing_names.append(tok)
    if "TypeVar(" in body:
        typing_names.append("TypeVar")
    if "__dmr_force_list__" in body:
        typing_names.append("ClassVar")
    if "@final\n" in body:
        typing_names.append("final")
    if has_constants:
        typing_names.append("Final")
    typing_names.sort()

    lines = [
        *stdlib_imports,
        f"from typing import {', '.join(typing_names)}",
        "",
        "import msgspec",
    ]
    if "Paginated[" in body:
        lines.append(f"from {render.pagination_module} import Paginated")
    lines.extend(
        [
            f"from {render.actor_module} import (",
            "    AnonActor,",
            "    AuthActor,",
            ")",
        ]
    )
    if referenced_schemas:
        lines.append(f"from {render.schemas_module} import (")
        lines.extend(f"    {name}," for name in sorted(referenced_schemas))
        lines.append(")")
    return "\n".join(lines) + "\n\n"


def _query_blocks(
    spec: dict[str, Any],
    operations: list[dict[str, Any]],
    *,
    constants: NumericConstants,
) -> list[str]:
    """Query-структуры операций: поля для to_struct сериализаторов."""
    blocks: list[str] = []
    for op in sorted(operations, key=lambda item: item["op"]):
        if not op["query_params"]:
            continue
        name = pascal_camel(op["op"]) + "Query"
        fields, force_list = query_struct_fields(
            spec,
            op["query_params"],
            owner=name,
            constants=constants,
        )
        if force_list:
            fields = [force_list_line(force_list), *fields]
        blocks.append(
            gen_struct(
                name,
                f"Query-параметры {name} из контракта.",
                fields,
            ),
        )
    return blocks


def gen_contracts(
    spec: dict[str, Any],
    render: RenderConfig,
    operations: list[dict[str, Any]],
) -> str:
    """Генерирует contracts.py: база + Query/Command-DTO + Protocol-порты."""
    command_blocks: list[str] = []
    by_service: dict[str, list[str]] = {}
    referenced_schemas: set[str] = set()
    constants: NumericConstants = {}

    for op in operations:
        cmd_block, signature, used = _process_op(
            spec,
            op,
            constants=constants,
        )
        if cmd_block is not None:
            command_blocks.append(cmd_block)
        referenced_schemas |= used
        by_service.setdefault(op["service"], []).append(signature)

    port_blocks = [
        f"class {service_name}Port(Protocol):\n"
        f'    """Контракт бизнес-логики для {service_name}."""\n'
        "\n" + "\n\n".join(methods) + "\n"
        for service_name, methods in sorted(by_service.items())
    ]
    body = "\n\n".join(
        [
            _foundation_block(render),
            *_query_blocks(spec, operations, constants=constants),
            *command_blocks,
            *port_blocks,
        ],
    )
    const_block = format_constants(constants)
    imports = _build_imports(
        render,
        body,
        referenced_schemas,
        has_constants=bool(constants),
    )
    return f"{render.file_header}{imports}{const_block}{body}"
