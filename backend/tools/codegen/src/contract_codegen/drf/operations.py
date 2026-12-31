"""Спека -> операции: url/method/auth/params/returns/errors + вызов сервиса.

Уровень "что генерировать" - чистые данные без строк кода. Из
фреймворк-специфики здесь только django_url (конвертеры путей) и правило
"422 пропускается: контракт описывает его как dev-артефакт валидации
ответов, транспорт его не возвращает". Если метод snake_case(operationId)
уже есть в services/, используется его ServiceMethod; если ещё не написан -
сигнатура выводится напрямую из спеки (tags[0] + security + params/body).
"""

from collections.abc import Iterator
from typing import Any

from contract_codegen.drf.wiring import wire_call_args
from contract_codegen.universal.introspect import ServiceMethod
from contract_codegen.universal.naming import pascal_camel, snake_case
from contract_codegen.universal.pymap import py_type
from contract_codegen.universal.spec import (
    HTTP_METHODS,
    auth_mode,
    op_parameters,
    resolve_ref,
)


def _iter_operations(
    spec: dict[str, Any],
) -> Iterator[tuple[str, dict[str, Any], str, dict[str, Any]]]:
    for spec_path, path_item in spec["paths"].items():
        for method, op in path_item.items():
            if method in HTTP_METHODS:
                yield spec_path, path_item, method, op


def _extract_body_name(op: dict[str, Any]) -> str | None:
    raw_body = (
        op.get("requestBody", {})
        .get("content", {})
        .get("application/json", {})
        .get("schema")
    )
    if raw_body and "$ref" in raw_body:
        return str(raw_body["$ref"]).split("/")[-1]
    return None


def _extract_content_disposition(
    spec: dict[str, Any],
    response_obj: dict[str, Any],
) -> str | None:
    headers = response_obj.get("headers", {})
    raw_header: dict[str, Any] | None = headers.get("Content-Disposition")
    if not isinstance(raw_header, dict):
        return None
    header = resolve_ref(spec, raw_header)
    value = header.get("example") or header.get("description")
    return str(value) if isinstance(value, str) and value else None


def _declared_response_headers(
    spec: dict[str, Any],
    response_obj: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Заголовки одного ответа спеки: {имя: {description, example}}.

    ``$ref``-заголовки резолвятся (спека модульная); ``example`` читается
    с уровня заголовка или из его ``schema`` - так описан WWW-Authenticate.
    """
    declared: dict[str, dict[str, Any]] = {}
    for name, raw_header in response_obj.get("headers", {}).items():
        header = resolve_ref(spec, raw_header)
        example: Any = header.get("example")
        if example is None:
            schema: dict[str, Any] = header.get("schema") or {}
            example = schema.get("example")
        declared[name] = {
            "description": header.get("description"),
            "example": example,
        }
    return declared


def _error_headers(
    spec: dict[str, Any],
    op: dict[str, Any],
) -> dict[int, dict[str, dict[str, Any]]]:
    """Заголовки ошибочных ответов из спеки (4xx, кроме 422).

    Контроллер описывает их HeaderSpec'ами в ResponseSpec - иначе
    реальные заголовки фреймворка (WWW-Authenticate на 401 от TokenAuth)
    валидатор ответов считает "лишними" и в dev (validate_responses)
    вместо 401 уходит 422 "extra real undescribed headers".
    """
    by_status: dict[int, dict[str, dict[str, Any]]] = {}
    for code, raw_response in op["responses"].items():
        if not code.startswith("4") or code == "422":
            continue
        response_obj = resolve_ref(spec, raw_response)
        declared = _declared_response_headers(spec, response_obj)
        if declared:
            by_status[int(code)] = declared
    return by_status


def _synthesize_service_method(
    spec: dict[str, Any],
    *,
    service_method: str,
    op: dict[str, Any],
    auth: str,
    body_name: str | None,
    has_url_params: bool,
) -> ServiceMethod:
    """Строит ServiceMethod из спеки, когда реализация ещё не написана."""
    tag = str(op["tags"][0])
    service_name = f"{pascal_camel(tag)}Service"
    kw_names: list[str] = []
    if auth in ("required", "optional"):
        kw_names.append("actor")
    has_data = has_url_params
    if not has_data and body_name is not None:
        body_props = spec["components"]["schemas"][body_name].get(
            "properties",
            {},
        )
        has_data = bool(body_props)
    if has_data:
        kw_names.append("command")
    return ServiceMethod(
        name=service_method,
        module=snake_case(tag),
        service=service_name,
        params=tuple(kw_names),
    )


def derive_operations(
    spec: dict[str, Any],
    methods: dict[str, ServiceMethod],
    skip_schemas: frozenset[str],
) -> list[dict[str, Any]]:
    """Собирает операции из спеки; отсутствующие методы выводятся из неё."""
    operations: list[dict[str, Any]] = []
    for spec_path, path_item, method, op in _iter_operations(spec):
        op_id: str = op["operationId"]
        service_method = snake_case(op_id)
        parameters = op_parameters(spec, path_item, op)
        path_params = [param for param in parameters if param["in"] == "path"]
        query_params = [
            param for param in parameters if param["in"] == "query"
        ]
        status_key = _success_status(op, op_id)
        returns, raw_media_type = derive_returns(
            spec,
            op,
            status_key,
            skip_schemas,
        )
        content_disposition = _extract_content_disposition(
            spec,
            op["responses"][status_key],
        )
        body_name = _extract_body_name(op)
        auth = auth_mode(op)
        info = methods.get(service_method) or _synthesize_service_method(
            spec,
            service_method=service_method,
            op=op,
            auth=auth,
            body_name=body_name,
            has_url_params=bool(path_params or query_params),
        )
        operation: dict[str, Any] = {
            "op": op_id,
            "controller": pascal_camel(op_id) + "Controller",
            "method": method,
            "url": django_url(spec, spec_path, path_params),
            "spec_path": spec_path,
            "summary": op.get("summary") or op_id,
            "tags": op["tags"],
            "auth": auth,
            "body": body_name,
            "query_params": query_params,
            "path_params": path_params,
            "returns": returns,
            "raw_media_type": raw_media_type,
            "content_disposition": content_disposition,
            "status": int(status_key),
            "errors": sorted(
                int(code)
                for code in op["responses"]
                if code.startswith("4") and code != "422"
            ),
            "error_headers": _error_headers(spec, op),
            "service": info.service,
            "service_module": info.module,
            "service_method": service_method,
        }
        operation["wired"] = wire_call_args(spec, operation, info)
        operations.append(operation)
    return operations


def _success_status(op: dict[str, Any], op_id: str) -> str:
    """Единственный 2xx-статус операции; ни одного или несколько - ошибка."""
    successes = [
        str(code) for code in op["responses"] if str(code).startswith("2")
    ]
    if not successes:
        msg = f"{op_id}: в спеке нет 2xx-ответа - не поддерживается"
        raise ValueError(msg)
    if len(successes) > 1:
        msg = (
            f"{op_id}: несколько 2xx-ответов {sorted(successes)}"
            " - не поддерживается"
        )
        raise ValueError(msg)
    return successes[0]


def group_ops(
    operations: list[dict[str, Any]],
) -> tuple[list[str], dict[str, list[dict[str, Any]]]]:
    """Группирует операции по URL: multi-method paths -> один контроллер."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for op in operations:
        groups.setdefault(op["url"], []).append(op)
    return list(groups), groups


def django_url(
    spec: dict[str, Any],
    spec_path: str,
    path_params: list[dict[str, Any]],
) -> str:
    """Спековый путь -> Django: /api/x/{id}/ -> api/x/<int:id>/."""
    url = spec_path.removeprefix("/")
    for parameter in path_params:
        json_type = resolve_ref(spec, parameter["schema"]).get("type")
        converter = {"integer": "int", "string": "str"}.get(str(json_type))
        if converter is None:
            msg = f"{spec_path}: нет конвертера для type={json_type}"
            raise ValueError(msg)
        url = url.replace(
            f"{{{parameter['name']}}}",
            f"<{converter}:{parameter['name']}>",
        )
    return url


def derive_returns(
    spec: dict[str, Any],
    op: dict[str, Any],
    status_key: str,
    skip_schemas: frozenset[str],
) -> tuple[str | None, str | None]:
    """Возвращает (аннотация возврата, media_type для не-JSON ответа)."""
    content = op["responses"][status_key].get("content", {})
    if not content:
        return None, None

    if "application/json" not in content:
        media_type, media_obj = next(iter(content.items()))
        raw_schema = media_obj.get("schema", {"type": "string"})
        return py_type(spec, raw_schema), media_type

    raw_schema = content["application/json"].get("schema")
    if raw_schema is None:
        return None, None
    if "$ref" not in raw_schema:
        return py_type(spec, raw_schema), None
    name: str = raw_schema["$ref"].split("/")[-1]
    if name not in skip_schemas:
        return name, None
    resolved = resolve_ref(spec, raw_schema)
    try:
        items = resolved["properties"]["page"]["properties"]["object_list"][
            "items"
        ]
    except KeyError as exc:
        msg = (
            f"{op['operationId']}: пагинация {name} ожидается"
            f" в форме page.object_list, но в схеме нет {exc}"
        )
        raise ValueError(msg) from exc
    item_name: str = items["$ref"].split("/")[-1]
    return f"Paginated[{item_name}]", None
