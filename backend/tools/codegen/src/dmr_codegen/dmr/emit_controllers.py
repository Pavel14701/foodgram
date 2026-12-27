"""Эмиттер controllers.py: query/path-структуры + контроллеры DMR.

Контроллеры обращаются к runtime (`resolve`, `build_*_actor`,
`raw_renderer`) через singleton `RUNTIME` из generated/runtime.py.
Все imports - внутри generated/; ни одного импорта из рукописного слоя.
"""

from typing import Any

from dmr_codegen.dmr.operations import group_ops
from dmr_codegen.dmr.wiring import WiredCall
from dmr_codegen.universal.naming import pascal_camel, pascal_snake
from dmr_codegen.universal.pymap import NumericConstants
from dmr_codegen.universal.render import RenderConfig
from dmr_codegen.universal.spec import (
    AUTH_OPTIONAL,
    AUTH_PUBLIC,
    AUTH_REQUIRED,
    auth_singleton_names,
    header_token_scheme,
)
from dmr_codegen.universal.structs import (
    force_list_line,
    format_constants,
    gen_struct,
    json_dumps,
    path_struct_fields,
    query_struct_fields,
)

HTTP_NAMES: dict[int, str] = {
    200: "OK",
    201: "CREATED",
    204: "NO_CONTENT",
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    429: "TOO_MANY_REQUESTS",
    409: "CONFLICT",
}

_PARAM_SOURCES: dict[str, str] = {
    "body": "parsed_body",
    "query": "parsed_query",
    "path": "parsed_path",
}

_CTRL_TOKEN_EXCLUDE: frozenset[str] = frozenset(
    {"Paginated", "Literal", "None", "Annotated", "Iterator", "Any"},
)


def auth_decorator_kwargs(scheme_name: str, auth: str) -> str:
    """Аргументы auth/security для декоратора @modify."""
    required_name, optional_name = auth_singleton_names(scheme_name)
    by_mode = {
        AUTH_REQUIRED: f"auth=[{required_name}]",
        AUTH_OPTIONAL: f"auth=[{optional_name}]",
        AUTH_PUBLIC: "auth=[], security=[]",
    }
    if auth in by_mode:
        return by_mode[auth]
    msg = f"Неизвестный auth-режим: {auth}"
    raise ValueError(msg)


def _schema_tokens(returns: str | None) -> set[str]:
    if not returns:
        return set()
    cleaned = returns
    for token in ("[", "]", "|", ","):
        cleaned = cleaned.replace(token, " ")
    return {
        part
        for part in cleaned.split()
        if "." not in part
        and part[:1].isupper()
        and part not in _CTRL_TOKEN_EXCLUDE
    }


def _header_spec_lines(op: dict[str, Any]) -> list[str]:
    """Строки ResponseSpec для ошибок: с HeaderSpec заявленных заголовков.

    Заголовки приходят из спеки (op["error_headers"]) - реальные
    заголовки фреймворка на ошибках (WWW-Authenticate на 401) не
    считаются "лишними" валидатором ответов (dev-режим). HeaderSpec
    required=False: в OpenAPI заголовки ответов опциональны, а часть
    401 (DomainError "пользователь не активен") уходит без challenge.
    """
    lines: list[str] = []
    for code in op["errors"]:
        headers: dict[str, Any] = op.get("error_headers", {})
        declared: dict[str, Any] = headers.get(code) or {}
        if not declared:
            lines.append(
                "ResponseSpec("
                f"ErrorModel, status_code=HTTPStatus.{HTTP_NAMES[code]})",
            )
            continue
        entries = ", ".join(
            _header_spec_entry(name, info) for name, info in declared.items()
        )
        lines.append(
            "ResponseSpec("
            f"ErrorModel, status_code=HTTPStatus.{HTTP_NAMES[code]}, "
            f"headers={{{entries}}})",
        )
    return lines


def _string_chunks(value: str, *, width: int = 44) -> list[str]:
    r"""Куски escaped-строки для неявной конкатенации (лимит строки 79).

    Рвет по границе кусков без разрыва escape-последовательностей
    (``\n``, ``\"``, ``\\``): значение строки не меняется, а исходник
    проходит линт E501 (ruff format длинные строки-литералы не рвёт).
    """
    escaped = json_dumps(value)
    inner = escaped[1:-1]
    chunks: list[str] = []
    start = 0
    while start < len(inner):
        end = min(start + width, len(inner))
        while end > start + 1 and inner[end - 1] == "\\":
            end -= 1  # не оставляем одиночный бэкслэш в конце куска
        chunks.append(inner[start:end])
        start = end
    return chunks


def _header_spec_entry(name: str, info: dict[str, Any]) -> str:
    """Одна запись HeaderSpec: только заполненные kwargs.

    Длинные description разбиваются на неявную конкатенацию строк.
    """
    kwargs: list[str] = []
    if info.get("description"):
        chunks = _string_chunks(info["description"])
        joined = "\n".join(f'    "{chunk}"' for chunk in chunks)
        kwargs.append(f"description=(\n{joined}\n    )")
    if info.get("example") is not None:
        kwargs.append(f"example={json_dumps(info['example'])}")
    kwargs.append("required=False")
    return f"{json_dumps(name)}: HeaderSpec({', '.join(kwargs)})"


def _modify_block(
    scheme_name: str,
    op: dict[str, Any],
    tail_lines: list[str],
) -> str:
    lines = [
        f'operation_id="{op["op"]}"',
        f"tags={json_dumps(op['tags'])}",
        auth_decorator_kwargs(scheme_name, op["auth"]),
        *tail_lines,
    ]
    if op["errors"]:
        extra = ", ".join(_header_spec_lines(op))
        lines.append(f"extra_responses=[{extra}]")
    body = "\n".join(f"        {line}," for line in lines)
    return f"    @modify(\n{body}\n    )\n"


def _call_expr(op: dict[str, Any]) -> str:
    wired: WiredCall = op["wired"]
    call = f"RUNTIME.resolve({op['service']}Port).{op['service_method']}"
    if not wired.actor and not wired.data_params:
        return f"{call}()"

    args: list[str] = []
    if wired.actor:
        args.append(f"actor=RUNTIME.build_{wired.actor}_actor(self.request),")
    if wired.data_params:
        cmd_name = f"{pascal_camel(op['op'])}Command"
        args.append(f"command={cmd_name}(")
        for param in wired.data_params:
            expr = f"{_PARAM_SOURCES[param.kind]}.{param.name}"
            if param.needs_missing:
                expr = f"to_missing({expr})"
            args.append(f"    {param.name}={expr},")
        args.append("),")

    indented = "\n".join(f"            {line}" for line in args)
    return f"{call}(\n{indented}\n        )"


def _handler_params(op: dict[str, Any]) -> str:
    params: list[str] = []
    if op["query_params"]:
        params.append(f"parsed_query: Query[{pascal_camel(op['op'])}Query]")
    if op["path_params"]:
        path_name = (
            pascal_snake("_".join(p["name"] for p in op["path_params"]))
            + "Path"
        )
        params.append(f"parsed_path: Path[{path_name}]")
    if op["body"]:
        params.append(f"parsed_body: Body[{op['body']}]")
    return "".join(f", {item}" for item in params)


def gen_controller(
    scheme_name: str,
    render: RenderConfig,
    op: dict[str, Any],
) -> tuple[str, str, str]:
    """Собирает (@modify, сигнатуру, тело) одного метода контроллера."""
    call_expr = _call_expr(op)
    if op["raw_media_type"] is not None:
        media_type = json_dumps(op["raw_media_type"])
        tail = [f"renderers=[RUNTIME.raw_renderer({media_type})]"]
        disposition = op["content_disposition"] or render.content_disposition
        if disposition:
            tail.append(
                'headers={"Content-Disposition": '
                f"NewHeader(value={json_dumps(disposition)})}}",
            )
        modify = _modify_block(scheme_name, op, tail)
        ctrl_return = "bytes" if "bytes" in (op["returns"] or "") else "str"
        signature = (
            f"    def {op['method']}(self{_handler_params(op)})"
            f" -> {ctrl_return}:\n"
        )
        if ctrl_return == "bytes":
            body = (
                f"        raw = {call_expr}\n"
                "        return (\n"
                "            raw if isinstance(raw, bytes)"
                ' else b"".join(raw)\n'
                "        )\n"
            )
            return modify, signature, body
        return modify, signature, f"        return {call_expr}\n"
    modify = _modify_block(
        scheme_name,
        op,
        [f"status_code=HTTPStatus.{HTTP_NAMES[op['status']]}"],
    )
    returns = op["returns"] or "None"
    signature = (
        f"    def {op['method']}(self{_handler_params(op)}) -> {returns}:\n"
    )
    prefix = "" if op["returns"] is None else "return "
    return modify, signature, f"        {prefix}{call_expr}\n"


def gen_controller_class(
    scheme_name: str,
    render: RenderConfig,
    ops: list[dict[str, Any]],
) -> str:
    """Генерирует класс Controller для одной группы операций."""
    methods = ["".join(gen_controller(scheme_name, render, op)) for op in ops]
    ops_list = ", ".join(f'"{op["op"]}"' for op in ops)
    cls_name = ops[0]["controller"]
    return (
        f"@final\nclass {cls_name}(Controller[MsgspecSerializer]):\n"
        f'    """Операции: {ops_list}."""\n\n' + "\n".join(methods)
    )


def _struct_blocks(
    spec: dict[str, Any],
    operations: list[dict[str, Any]],
    *,
    constants: NumericConstants,
) -> list[str]:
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
            gen_struct(name, f"Query-параметры {name} из контракта.", fields),
        )
    seen_paths: set[tuple[str, ...]] = set()
    for op in operations:
        if not op["path_params"]:
            continue
        key = tuple(p["name"] for p in op["path_params"])
        if key not in seen_paths:
            seen_paths.add(key)
            name = pascal_snake("_".join(key)) + "Path"
            blocks.append(
                gen_struct(
                    name,
                    f"Path-параметры {name} из контракта.",
                    path_struct_fields(
                        spec,
                        op["path_params"],
                        owner=name,
                        constants=constants,
                    ),
                ),
            )
    return blocks


def _op_field_lines(
    spec: dict[str, Any],
    op: dict[str, Any],
) -> list[str]:
    lines: list[str] = []
    if op["query_params"]:
        fields, force_list = query_struct_fields(spec, op["query_params"])
        if force_list:
            lines.append(force_list_line(force_list))
        lines.extend(fields)
    if op["path_params"]:
        lines.extend(path_struct_fields(spec, op["path_params"]))
    return lines


def _import_from(module: str, names: list[str]) -> list[str]:
    return [
        f"from {module} import (",
        *(f"    {name}," for name in names),
        ")",
    ]


def _imports_block(
    spec: dict[str, Any],
    scheme_name: str,
    render: RenderConfig,
    operations: list[dict[str, Any]],
    *,
    has_constants: bool,
) -> str:
    all_fields = [
        line for op in operations for line in _op_field_lines(spec, op)
    ]
    schema_names = sorted(
        {op["body"] for op in operations if op["body"]}
        | {
            token
            for op in operations
            for token in _schema_tokens(op["returns"])
        },
    )
    has_raw = any(op["raw_media_type"] is not None for op in operations)
    has_header_specs = any(
        any(op.get("error_headers", {}).values()) for op in operations
    )
    has_paginated = any(
        op["returns"]
        and (op["returns"] == "Paginated" or "Paginated[" in op["returns"])
        for op in operations
    )
    contracts_imports = sorted(
        {
            "to_missing",
            *(f"{op['service']}Port" for op in operations),
            *(
                f"{pascal_camel(op['op'])}Command"
                for op in operations
                if op["wired"].data_params
            ),
        },
    )

    stdlib_imports = ["from http import HTTPStatus"]
    for mod in ("datetime", "decimal", "uuid"):
        if any(f"{mod}." in line for line in all_fields):
            stdlib_imports.append(f"import {mod}")

    typing_names: list[str] = ["final"]
    if any("Any" in line for line in all_fields):
        typing_names.append("Any")
    if any("Annotated[" in line for line in all_fields):
        typing_names.append("Annotated")
    if any("__dmr_force_list__" in line for line in all_fields):
        typing_names.append("ClassVar")
    if any("Literal[" in line for line in all_fields):
        typing_names.append("Literal")
    if has_constants:
        typing_names.append("Final")
    typing_names.sort()

    required_name, optional_name = auth_singleton_names(scheme_name)
    imports = [
        *stdlib_imports,
        f"from typing import {', '.join(typing_names)}",
        "",
        "import msgspec",
        "from dmr import Body, Controller, Path, Query, ResponseSpec, modify",
        "from dmr.errors import ErrorModel",
        *(
            _import_from(
                "dmr.headers",
                ["HeaderSpec", *(["NewHeader"] if has_raw else [])],
            )
            if has_header_specs or has_raw
            else []
        ),
        *(["from dmr.pagination import Paginated"] if has_paginated else []),
        "from dmr.plugins.msgspec import MsgspecSerializer",
        "",
        *_import_from(
            f"{render.generated_package}.auth",
            [optional_name, required_name],
        ),
        *_import_from(render.contracts_module, contracts_imports),
        f"from {render.runtime_module} import RUNTIME",
        *(
            _import_from(render.schemas_module, schema_names)
            if schema_names
            else []
        ),
    ]
    return "\n".join(imports) + "\n"


def gen_controllers(
    spec: dict[str, Any],
    render: RenderConfig,
    operations: list[dict[str, Any]],
) -> str:
    """Генерирует содержимое controllers.py целиком."""
    scheme_name, _ = header_token_scheme(spec)
    group_order, groups = group_ops(operations)
    controller_blocks = [
        gen_controller_class(scheme_name, render, groups[url])
        for url in group_order
    ]
    constants: NumericConstants = {}
    structs = "\n".join(
        _struct_blocks(spec, operations, constants=constants),
    )
    controllers = "\n".join(controller_blocks)
    imports = _imports_block(
        spec,
        scheme_name,
        render,
        operations,
        has_constants=bool(constants),
    )
    header = render.file_header + imports
    const_block = format_constants(constants)
    return f"{header}\n\n{const_block}{structs}\n\n{controllers}"
