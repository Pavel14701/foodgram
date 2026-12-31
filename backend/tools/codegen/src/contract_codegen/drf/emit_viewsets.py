"""Эмиттер viewsets/: DRF ViewSet'ы по тегам контракта.

По ViewSet на тег (раскладка тега -> модуль - RenderConfig.viewset_
modules); план действий даёт drf.layout. Правила:

- стандартные маршруты роутера для коллекции и элемента (list/create/
  retrieve/partial_update/destroy), кастомные пути - @action;
- auth-набор на действие: карта _auth_by_action, публичные операции
  дают пустой кортеж; несколько методов одного URL дают одно действие
  с ветвлением по request.method (DRF не вешает два @action на один
  url_path);
- тело ветки: сериализатор входа (body/query), вызов сервиса через
  RUNTIME.resolve(Port), ответ - сериализатор выхода; путь - из
  self.kwargs[lookup];
- бинарный ответ (PDF) - HttpResponse с Content-Type и
  Content-Disposition из RenderConfig (константа CONTENT_DISPOSITION
  в шапке модуля); длинные строки аргументов переносятся ruff format.
"""

import textwrap
from typing import Any

from contract_codegen.drf.layout import Action, Branch, ViewSetPlan
from contract_codegen.universal.naming import pascal_camel
from contract_codegen.universal.render import RenderConfig

HTTP_NAMES: dict[int, str] = {
    200: "OK",
    201: "CREATED",
    204: "NO_CONTENT",
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    429: "TOO_MANY_REQUESTS",
}

_AUTH_SINGLETONS: dict[str, str] = {
    "public": "",
    "optional": "token_auth_optional",
    "required": "token_auth_required",
}

_INDENT = " " * 4
_LINE_LIMIT = 79

_COMMON_MODULE = "common"


def gen_viewsets_init(
    plans: list[ViewSetPlan],
    render: RenderConfig,
) -> str:
    """viewsets/__init__.py: re-export classes for api.generated.urls."""
    by_module: dict[str, list[ViewSetPlan]] = {}
    for plan in plans:
        by_module.setdefault(plan.module, []).append(plan)
    lines: list[str] = []
    all_names: list[str] = []
    for module, group in sorted(by_module.items()):
        names = sorted(plan.class_name for plan in group)
        lines.append(
            f"from {render.generated_package}.viewsets.{module} import (",
        )
        lines.extend(f"    {name}," for name in names)
        lines.append(")")
        all_names.extend(names)
    body = "\n".join(lines)
    tail = ""
    if body:
        tail = "\n\n__all__ = [\n"
        tail += "".join(f'    "{name}",\n' for name in sorted(all_names))
        tail += "]\n"
    return render.file_header + body + tail


def gen_viewsets(
    plans: list[ViewSetPlan],
    render: RenderConfig,
    module_map: dict[str, str],
    envelope_map: dict[str, str],
) -> dict[str, str]:
    """Все файлы viewsets/: по модулю на группу тегов."""
    owners = _serializer_owners(module_map, envelope_map)
    for plan in plans:
        for action in plan.actions:
            for branch in action.branches:
                if branch.op["query_params"]:
                    query = f"{pascal_camel(str(branch.op['op']))}"
                    owners[f"{query}QuerySerializer"] = "queries"
    files: dict[str, str] = {}
    by_module: dict[str, list[ViewSetPlan]] = {}
    for plan in plans:
        by_module.setdefault(plan.module, []).append(plan)
    for module, group in sorted(by_module.items()):
        files[f"viewsets/{module}.py"] = _module_file(
            render,
            owners,
            envelope_map,
            module=module,
            plans=group,
        )
    return files


def _serializer_owners(
    module_map: dict[str, str],
    envelope_map: dict[str, str],
) -> dict[str, str]:
    """{класс сериализатора -> модуль serializers/} для импортов."""
    owners: dict[str, str] = {}
    for schema, module in module_map.items():
        owners[f"{schema}Serializer"] = module
    for envelope in envelope_map.values():
        owners[f"{envelope}Serializer"] = _COMMON_MODULE
        owners[f"Page{envelope[len('Paginated') :]}Serializer"] = (
            _COMMON_MODULE
        )
    return owners


def _module_file(
    render: RenderConfig,
    owners: dict[str, str],
    envelope_map: dict[str, str],
    *,
    module: str,
    plans: list[ViewSetPlan],
) -> str:
    """Один модуль viewsets/<module>.py."""
    used: dict[str, set[str]] = {
        "auth": set(),
        "contracts": set(),
        "serializers": set(),
    }
    classes: list[str] = []
    for plan in plans:
        classes.append(_viewset_class(plan, envelope_map, used=used))
    body = "\n\n".join(classes)
    head = render.file_header + _imports(
        render,
        owners,
        body,
        used,
        has_binary="CONTENT_DISPOSITION" in body,
    )
    if "CONTENT_DISPOSITION" in body:
        disposition = render.content_disposition
        head += f"\nCONTENT_DISPOSITION: Final = {disposition!r}\n\n"
        media = next(
            str(branch.op["raw_media_type"])
            for plan in plans
            for action in plan.actions
            for branch in action.branches
            if branch.op["raw_media_type"] is not None
        )
        class_name = _renderer_name(media)
        head += (
            f"\n\n@final\nclass {class_name}(BinaryRenderer):\n"
            f'    """Рендерер {media} для бинарного ответа контракта."""'
            f"\n\n    media_type = {media!r}\n"
            f"    format = {media.rsplit('/', 1)[1]!r}\n\n"
        )
    return head + "\n" + body + "\n"


def _renderer_name(media_type: str) -> str:
    """Имя сгенерированного класса рендерера по media type."""
    parts = [
        part.capitalize() for part in media_type.replace("-", "_").split("/")
    ]
    return "".join(parts) + "Renderer"


def _imports(
    render: RenderConfig,
    owners: dict[str, str],
    body: str,
    used: dict[str, set[str]],
    *,
    has_binary: bool,
) -> str:
    """Блок импортов модуля viewsets."""
    lines: list[str] = ["from http import HTTPStatus"]
    typing_names = ["ClassVar"]
    if "@final" in body:
        typing_names.append("final")
    if "CONTENT_DISPOSITION" in body:
        typing_names.append("Final")
    lines.append(f"from typing import {', '.join(sorted(typing_names))}")
    if has_binary:
        lines.append("")
        lines.append("from api.renderers import BinaryRenderer")
    lines.append("")
    lines.append("from rest_framework.authentication import (")
    lines.append("    BaseAuthentication,")
    lines.append(")")
    if "@action(" in body:
        lines.append("from rest_framework.decorators import action")
    lines.append("from rest_framework.request import Request")
    lines.append("from rest_framework.response import Response")
    lines.append("")
    for name in sorted(used["auth"]):
        lines.append(f"from {render.generated_package}.auth import {name}")
    contract_names = sorted(used["contracts"])
    if contract_names:
        lines.append(f"from {render.contracts_module} import (")
        lines.extend(f"    {name}," for name in contract_names)
        lines.append(")")
    if "query_data(" in body:
        lines.append(f"from {render.serialization_module} import query_data")
    serializer_imports: dict[str, set[str]] = {}
    for name in sorted(used["serializers"]):
        serializer_imports.setdefault(owners[name], set()).add(name)
    for target, names in sorted(serializer_imports.items()):
        lines.append(
            f"from {render.generated_package}.serializers.{target} import (",
        )
        lines.extend(f"    {name}," for name in sorted(names))
        lines.append(")")
    lines.append(f"from {render.runtime_module} import RUNTIME")
    lines.append(f"from {render.views_module} import ContractViewSet")
    return "\n".join(lines) + "\n\n"


def _viewset_class(
    plan: ViewSetPlan,
    envelope_map: dict[str, str],
    *,
    used: dict[str, set[str]],
) -> str:
    """Класс одного ViewSet: lookup, auth-карта, действия."""
    body_lines: list[str] = [
        f"@final\nclass {plan.class_name}(ContractViewSet):",
        f'    """Операции тега "{plan.tag}" (пути /api/v1/**)."""',
        "",
    ]
    if plan.lookup is not None:
        body_lines.append(f'    lookup_url_kwarg = "{plan.lookup}"')
        body_lines.append('    lookup_value_regex = "[1-9][0-9]*"')
        body_lines.append("")
    body_lines.append(_auth_map(plan, used=used))
    methods: list[str] = []
    for action in plan.actions:
        if action.url_path is None:
            for branch in action.branches:
                methods.append(
                    _standard_method(
                        branch,
                        envelope_map,
                        used=used,
                    )
                )
        else:
            methods.append(_action_block(action, envelope_map, used=used))
    return "\n".join(body_lines) + "\n" + "\n\n".join(methods)


def _auth_map(plan: ViewSetPlan, *, used: dict[str, set[str]]) -> str:
    """Карта _auth_by_action: имя действия -> аутентификаторы."""
    entries: dict[str, str] = {}
    for action in plan.actions:
        if action.url_path is None:
            # Стандартные маршруты: у каждой ветки своё имя метода
            # (list/create/...) и свой auth-режим операции.
            for branch in action.branches:
                mode = str(branch.op["auth"])
                singleton = _AUTH_SINGLETONS[mode]
                entries[branch.method] = (
                    "()" if not singleton else f"({singleton},)"
                )
                if singleton:
                    used["auth"].add(singleton)
            continue
        modes = {str(branch.op["auth"]) for branch in action.branches}
        if len(modes) != 1:
            msg = (
                f"{plan.class_name}.{action.name}: разные auth-режимы "
                f"ветвей {sorted(modes)}"
            )
            raise ValueError(msg)
        mode = modes.pop()
        singleton = _AUTH_SINGLETONS[mode]
        entries[action.name] = "()" if not singleton else f"({singleton},)"
        if singleton:
            used["auth"].add(singleton)
    rows = "\n".join(
        f'        "{name}": {entries[name]},' for name in sorted(entries)
    )
    return (
        "    _auth_by_action: ClassVar["
        "dict[str, tuple[BaseAuthentication, ...]]] = {\n"
        f"{rows}\n"
        "    }\n"
    )


def _action_block(
    action: Action,
    envelope_map: dict[str, str],
    *,
    used: dict[str, set[str]],
) -> str:
    """@action-метод: декоратор, ветвления по методам, docstring."""
    methods = ", ".join(f'"{method.upper()}"' for method in action.methods)
    detail = "True" if action.detail else "False"
    extra = ""
    if any(
        branch.op["raw_media_type"] is not None for branch in action.branches
    ):
        media = next(
            str(branch.op["raw_media_type"])
            for branch in action.branches
            if branch.op["raw_media_type"] is not None
        )
        extra = f", renderer_classes=[{_renderer_name(media)}]"
    decorator = (
        f"    @action(detail={detail}, methods=[{methods}], "
        f'url_path="{action.url_path}"{extra})'
    )
    first = action.branches[0].op
    summary = str(first.get("summary") or first["op"])
    joined = "/".join(str(method).upper() for method in action.methods)
    doc = _doc_lines(joined, str(first["spec_path"]), summary)
    return_annotation = "Response"
    signature = (
        "    def "
        f"{action.name}(self, request: Request, *args: object, "
        f"**kwargs: object) -> {return_annotation}:"
    )
    parts = [decorator, signature, doc]
    if len(action.branches) == 1:
        parts.append(
            _branch_body(
                action.branches[0],
                _INDENT * 2,
                used=used,
                envelope_map=envelope_map,
            )
        )
        return "\n".join(parts) + "\n"
    for branch in action.branches[1:]:
        method = str(branch.op["method"]).upper()
        parts.append(f'        if request.method == "{method}":')
        parts.append(
            _branch_body(
                branch,
                _INDENT * 3,
                used=used,
                envelope_map=envelope_map,
            )
        )
    parts.append(
        _branch_body(
            action.branches[0],
            _INDENT * 2,
            used=used,
            envelope_map=envelope_map,
        )
    )
    return "\n".join(parts) + "\n"


def _standard_method(
    branch: Branch,
    envelope_map: dict[str, str],
    *,
    used: dict[str, set[str]],
) -> str:
    """Стандартный метод роутера (list/create/retrieve/...)."""
    op = branch.op
    summary = str(op.get("summary") or op["op"])
    doc = _doc_lines(str(op["method"]).upper(), str(op["spec_path"]), summary)
    signature = (
        "    def "
        f"{branch.method}(self, request: Request, *args: object, "
        "**kwargs: object) -> Response:"
    )
    parts = [signature, doc]
    parts.append(
        _branch_body(
            branch,
            _INDENT * 2,
            used=used,
            envelope_map=envelope_map,
        )
    )
    return "\n".join(parts) + "\n"


def _doc_lines(joined: str, path: str, summary: str) -> str:
    """Docstring действия: одна строка или перенос по лимиту 79.

    Многострочный вариант удовлетворяет D205 и D415: сначала summary
    (с точкой), пустая строка, затем строка маршрута.
    """
    single = f"{joined} {path}: {summary}."
    if 9 + len(single) + 3 <= _LINE_LIMIT:
        return f'        """{single}"""'
    route = f"{joined} {path}."
    body = textwrap.wrap(f"{summary}.", width=60)
    lines = [f'        """{body[0]}', ""]
    lines.extend(f"        {line}" for line in body[1:])
    lines.append(f"        {route}")
    lines.append('        """')
    return "\n".join(lines)


def _branch_body(
    branch: Branch,
    indent: str,
    *,
    used: dict[str, set[str]],
    envelope_map: dict[str, str],
) -> str:
    """Тело ветки: разбор входа, вызов сервиса, ответ."""
    op = branch.op
    if op["raw_media_type"] is not None:
        return _binary_body(op, indent, used=used)
    lines: list[str] = []
    if op["body"]:
        serializer = f"{op['body']}Serializer"
        used["serializers"].add(serializer)
        lines.append(f"{indent}serializer = {serializer}(data=request.data)")
        lines.append(f"{indent}serializer.is_valid(raise_exception=True)")
        lines.append(f"{indent}payload = serializer.to_struct()")
    if op["query_params"]:
        query_serializer = f"{pascal_camel(str(op['op']))}QuerySerializer"
        used["serializers"].add(query_serializer)
        lines.append(
            f"{indent}query = {query_serializer}("
            "data=query_data(request.query_params))",
        )
        lines.append(f"{indent}query.is_valid(raise_exception=True)")
        lines.append(f"{indent}filters = query.to_struct()")
    if any(param.needs_missing for param in op["wired"].data_params):
        used["contracts"].add("to_missing")
    used["contracts"].add(f"{op['service']}Port")
    call = f"RUNTIME.resolve({op['service']}Port).{op['service_method']}"
    args = _call_args(op, used=used)
    if op["returns"] is None:
        if len(args) == 1:
            lines.append(f"{indent}{call}({args[0]})")
        else:
            lines.append(f"{indent}{call}(")
            lines.extend(f"{indent}    {arg}," for arg in args)
            lines.append(f"{indent})")
        status = f"HTTPStatus.{HTTP_NAMES[int(op['status'])]}"
        lines.append(f"{indent}return Response(status={status})")
        return "\n".join(lines)
    lines.append(f"{indent}result = {call}(")
    lines.extend(f"{indent}    {arg}," for arg in args)
    lines.append(f"{indent})")
    lines.append(
        _return_line(op, indent, used=used, envelope_map=envelope_map),
    )
    return "\n".join(lines)


def _call_args(op: dict[str, Any], *, used: dict[str, set[str]]) -> list[str]:
    """Аргументы вызова сервиса: актор и команда из wired."""
    args: list[str] = []
    if op["wired"].actor:
        args.append(f"actor=RUNTIME.build_{op['wired'].actor}_actor(request)")
    if op["wired"].data_params:
        command = f"{pascal_camel(str(op['op']))}Command"
        used["contracts"].add(command)
        kwargs = ", ".join(
            _kwarg_expr(param) for param in op["wired"].data_params
        )
        args.append(f"command={command}({kwargs})")
    return args


def _kwarg_expr(param: Any) -> str:
    """Аргумент команды: источник по kind (body/query/path)."""
    name = str(param.name)
    if param.kind == "body":
        source = f"payload.{name}"
    elif param.kind == "query":
        source = f"filters.{name}"
    else:
        source = f'self.kwargs["{name}"]'
    if param.needs_missing:
        source = f"to_missing({source})"
    return f"{name}={source}"


def _return_line(
    op: dict[str, Any],
    indent: str,
    *,
    used: dict[str, set[str]],
    envelope_map: dict[str, str],
) -> str:
    """Ответ ветки: сериализатор выхода и статус контракта."""
    returns = op["returns"]
    status = f"HTTPStatus.{HTTP_NAMES[int(op['status'])]}"
    paginated_prefix = len("Paginated[")
    list_prefix = len("list[")
    if isinstance(returns, str) and returns.startswith("Paginated["):
        item = returns[paginated_prefix:-1]
        serializer = f"{envelope_map[item]}Serializer"
        used["serializers"].add(serializer)
        data = f"{serializer}(result).data"
    elif isinstance(returns, str) and returns.startswith("list["):
        item = returns[list_prefix:-1]
        serializer = f"{item}Serializer"
        used["serializers"].add(serializer)
        data = f"{serializer}(result, many=True).data"
    else:
        serializer = f"{returns}Serializer"
        used["serializers"].add(serializer)
        data = f"{serializer}(result).data"
    return f"{indent}return Response({data}, status={status})"


def _binary_body(
    op: dict[str, Any],
    indent: str,
    *,
    used: dict[str, set[str]],
) -> str:
    """Бинарный ответ (PDF): Response с заголовками контракта."""
    used["contracts"].add(f"{op['service']}Port")
    call = f"RUNTIME.resolve({op['service']}Port).{op['service_method']}"
    media = str(op["raw_media_type"])
    return "\n".join(
        [
            f"{indent}raw = {call}(",
            f"{indent}    actor=RUNTIME.build_auth_actor(request),",
            f"{indent})",
            f"{indent}payload = raw if isinstance(raw, bytes) "
            'else b"".join(raw)',
            f"{indent}response = Response(payload, content_type={media!r})",
            f'{indent}response["Content-Disposition"] = CONTENT_DISPOSITION',
            f"{indent}return response",
        ]
    )
