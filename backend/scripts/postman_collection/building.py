"""Сборка файлов коллекции: запросы, примеры, определения и раскладка."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from scripts.postman_collection.constants import (
    ACCEPT_BY_MEDIA_TYPE,
    BODY_VARS,
    BUNDLE_PATH,
    CLIENT_ERROR_MIN,
    COLLECTION_DIR,
    COLLECTION_VARIABLES,
    ERROR_EXAMPLE_NAME,
    FOLDER_DESCRIPTIONS,
    FOLDER_ORDER,
    NUMERIC_BODY_VARS,
    PATH_VARS,
    ROOT_DESCRIPTION,
    RUN_ORDER,
    STATUS_TEXT,
    SUCCESS_MAX,
    SUCCESS_MIN,
    THROTTLED_CODE,
    TOO_MANY_REQUESTS_BODY,
    GenerationError,
)
from scripts.postman_collection.pm_scripts import _scripts_for
from scripts.postman_collection.spec import (
    _iter_operations,
    _resolve,
    _resolved_example,
)
from scripts.postman_collection.writer import _dump_yaml


@dataclass(frozen=True)
class _RequestPlan:
    """Данные запроса, общие для файла запроса и его примеров."""

    url: str
    method: str
    headers: dict[str, str]
    body: Any


#: Запись папки: имя запроса, файл запроса, его сохранённые примеры.
_FolderEntry = tuple[str, dict[str, Any], list[dict[str, Any]]]


def _safe_name(name: str) -> str:
    """Имя файла: без слэшей и двоеточий; кириллица сохраняется."""
    for char in ("/", "\\", ":"):
        name = name.replace(char, " ")
    return name.strip()


def _json_block(data: Any) -> str:
    """JSON-текст тела; плейсхолдеры "@@имя@@" дают {{имя}} без кавычек."""
    text = json.dumps(data, ensure_ascii=False, indent=2)
    return re.sub(r'"@@([A-Za-z0-9_]+)@@"', r"{{\1}}", text)


def _substitute_body(
    example: Any,
    substitutions: Mapping[str, str],
    numeric: Sequence[tuple[str, int, str]],
) -> Any:
    """Копия примера с заменой полей на переменные коллекции.

    Строковые поля из BODY_VARS получают значение-переменную; числовые
    (id ингредиентов) - плейсхолдер "@@имя@@", который _json_block
    превращает в {{имя}} без кавычек, чтобы в JSON осталось число.
    """
    body = json.loads(json.dumps(example, ensure_ascii=False))
    for key, value in substitutions.items():
        body[key] = value
    for section, index, var_name in numeric:
        rows = body.get(section)
        if isinstance(rows, list) and index < len(rows):
            rows[index]["id"] = f"@@{var_name}@@"
    return body


def _headers_for(
    operation: Mapping[str, Any],
    document: Mapping[str, Any],
    has_body: bool,
) -> dict[str, str]:
    """Заголовки запроса: Accept по success-ответу, Content-Type по телу."""
    media = "application/json"
    for _status, response in operation.get("responses", {}).items():
        code = int(_status)
        if not SUCCESS_MIN <= code < SUCCESS_MAX:
            continue
        content = _resolve(response, document).get("content", {})
        if isinstance(content, Mapping) and content:
            media = str(next(iter(content)))
            break
    headers = {"Accept": ACCEPT_BY_MEDIA_TYPE.get(media, "application/json")}
    if has_body:
        headers["Content-Type"] = "application/json"
    return headers


def _query_entries(
    operation: Mapping[str, Any], document: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Query-параметры запроса по примерам контракта."""
    entries: list[dict[str, Any]] = []
    for parameter in operation.get("parameters", []):
        resolved = _resolve(parameter, document)
        if resolved.get("in") != "query":
            continue
        example = resolved.get("example")
        if example is None and isinstance(resolved.get("schema"), Mapping):
            example = resolved["schema"].get("example")
        if example is None or isinstance(example, Mapping):
            continue
        values = example if isinstance(example, list) else [example]
        for value in values:
            entries.append(
                {
                    "key": str(resolved.get("name")),
                    "value": str(value),
                    "disabled": False,
                }
            )
    return entries


def _url_for(
    path: str,
    operation: Mapping[str, Any],
    document: Mapping[str, Any],
) -> str:
    """URL запроса: {{baseUrl}} + путь с path-параметрами и query."""
    url = path
    for parameter in operation.get("parameters", []):
        resolved = _resolve(parameter, document)
        if resolved.get("in") != "path":
            continue
        name = str(resolved.get("name"))
        placeholder = f"{{{name}}}"
        value = PATH_VARS.get(name, str(resolved.get("example", name)))
        url = url.replace(placeholder, value)
    entries = _query_entries(operation, document)
    if entries:
        query = "&".join(
            f"{entry['key']}={entry['value']}" for entry in entries
        )
        url = f"{url}?{query}"
    return "{{baseUrl}}" + url


def _request_auth(operation: Mapping[str, Any]) -> dict[str, Any]:
    """Auth-блок по security операции: noauth или apikey с {{apiKey}}."""
    if not operation.get("security"):
        return {"type": "noauth"}
    return {
        "type": "apikey",
        "credentials": {
            "key": "Authorization",
            "value": "{{apiKey}}",
            "in": "header",
        },
    }


def _success_response(
    operation: Mapping[str, Any], document: Mapping[str, Any]
) -> tuple[int, Mapping[str, Any]]:
    """Первый 2xx-ответ операции: (код, ответ)."""
    for status, response in operation.get("responses", {}).items():
        code = int(status)
        if SUCCESS_MIN <= code < SUCCESS_MAX:
            resolved = _resolve(response, document)
            return code, resolved
    msg = "у операции нет 2xx-ответа"
    raise GenerationError(msg)


def _response_example(
    response: Mapping[str, Any], document: Mapping[str, Any]
) -> Any:
    """Пример тела ответа: пример media type или его схемы."""
    content = response.get("content", {})
    if not isinstance(content, Mapping):
        return None
    for media in content.values():
        media = _resolve(media, document)
        if not isinstance(media, Mapping):
            continue
        if "example" in media:
            return media["example"]
        examples = media.get("examples")
        if isinstance(examples, Mapping) and examples:
            first = next(iter(examples.values()))
            if isinstance(first, Mapping) and "value" in first:
                return first["value"]
        schema = media.get("schema")
        if schema is not None:
            example = _resolved_example(schema, document)
            if example is not None:
                return example
    return None


def _response_headers(
    response: Mapping[str, Any], document: Mapping[str, Any]
) -> dict[str, str]:
    """Заголовки примера ответа: Content-Type и заданные в спеке."""
    headers: dict[str, str] = {}
    content = response.get("content", {})
    if isinstance(content, Mapping) and content:
        headers["Content-Type"] = str(next(iter(content)))
    spec_headers = response.get("headers", {})
    if isinstance(spec_headers, Mapping):
        for name, header in spec_headers.items():
            resolved = _resolve(header, document)
            if isinstance(resolved, Mapping) and "example" in resolved:
                headers[str(name)] = str(resolved["example"])
    return headers


def _body_block(body: Any) -> dict[str, str]:
    """Блок body примера; без тела - пустой текст (требование схемы)."""
    if body is None:
        return {"type": "text", "content": ""}
    return {"type": "json", "content": _json_block(body)}


def _example_request(
    url: str,
    method: str,
    headers: Mapping[str, str],
    body: Any,
) -> dict[str, Any]:
    """Блок request у сохранённых примеров (как в существующей коллекции)."""
    request: dict[str, Any] = {
        "url": url,
        "method": method,
        "headers": {"Accept": headers.get("Accept", "application/json")},
    }
    if body is not None:
        request["body"] = _body_block(body)
    return request


def _saved_examples(
    *,
    operation: Mapping[str, Any],
    document: Mapping[str, Any],
    plan: _RequestPlan,
) -> list[dict[str, Any]]:
    """Примеры: success-ответ и по одному на каждый задекларированный 4xx."""
    example_request = _example_request(
        plan.url, plan.method, plan.headers, plan.body
    )
    code, success = _success_response(operation, document)
    response: dict[str, Any] = {
        "statusCode": code,
        "statusText": STATUS_TEXT[code],
        "headers": _response_headers(success, document),
    }
    success_body = _response_example(success, document)
    response["body"] = _body_block(success_body)
    examples = [
        {
            "name": f"Успешный ответ ({code})",
            "request": example_request,
            "response": response,
        }
    ]
    for status, response_ref in operation.get("responses", {}).items():
        error_code = int(status)
        if error_code < CLIENT_ERROR_MIN:
            continue
        resolved = _resolve(response_ref, document)
        error_response: dict[str, Any] = {
            "statusCode": error_code,
            "statusText": STATUS_TEXT[error_code],
            "headers": _response_headers(resolved, document),
        }
        if error_code == THROTTLED_CODE and "content" not in resolved:
            error_body: Any = TOO_MANY_REQUESTS_BODY
        else:
            error_body = _response_example(resolved, document)
        error_response["body"] = _body_block(error_body)
        examples.append(
            {
                "name": ERROR_EXAMPLE_NAME[error_code],
                "request": example_request,
                "response": error_response,
            }
        )
    return examples


def _build_request(
    *,
    document: Mapping[str, Any],
    path: str,
    method: str,
    name: str,
    order: int,
    operation: Mapping[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Файл запроса: описание, url, method, заголовки, тело, auth, скрипты."""
    operation_id = str(operation.get("operationId"))
    body_data = None
    request_body = operation.get("requestBody")
    if isinstance(request_body, Mapping):
        content = request_body.get("content", {})
        json_media = content.get("application/json")
        if json_media is not None:
            schema = _resolve(json_media, document).get("schema")
            example = _resolved_example(schema, document)
            if example is not None:
                body_data = _substitute_body(
                    example,
                    BODY_VARS.get(operation_id, {}),
                    NUMERIC_BODY_VARS.get(operation_id, ()),
                )
    headers = _headers_for(operation, document, body_data is not None)
    summary = str(operation.get("summary", name)).strip()
    request: dict[str, Any] = {"$kind": "http-request"}
    description = str(operation.get("description", "")).strip()
    if description:
        request["description"] = description
    request["url"] = _url_for(path, operation, document)
    request["method"] = method.upper()
    request["headers"] = headers
    entries = _query_entries(operation, document)
    if entries:
        request["queryParams"] = entries
    if body_data is not None:
        request["body"] = {
            "type": "json",
            "content": _json_block(body_data),
        }
    request["auth"] = _request_auth(operation)
    scripts = _scripts_for(operation_id, summary)
    if scripts:
        request["scripts"] = scripts
    request["settings"] = {}
    request["examples"] = f"./.resources/{name}.resources/examples"
    request["order"] = order
    plan = _RequestPlan(
        url=request["url"],
        method=request["method"],
        headers=headers,
        body=body_data,
    )
    return request, _saved_examples(
        operation=operation, document=document, plan=plan
    )


def _root_definition() -> dict[str, Any]:
    return {
        "$kind": "collection",
        "description": ROOT_DESCRIPTION,
        "variables": dict(COLLECTION_VARIABLES),
    }


def _folder_definition(description: str, order: int) -> dict[str, Any]:
    return {"$kind": "collection", "description": description, "order": order}


def build_collection(files_root: Path = COLLECTION_DIR) -> dict[Path, str]:
    """Собирает файлы коллекции: путь -> текст (без записи на диск)."""
    document = yaml.safe_load(BUNDLE_PATH.read_text(encoding="utf-8"))
    if not isinstance(document, Mapping):
        msg = "бандл openapi.yaml должен быть отображением"
        raise GenerationError(msg)

    placement: dict[str, tuple[str, int]] = {}
    counters: dict[str, int] = {}
    for folder, operation_id in RUN_ORDER:
        counters[folder] = counters.get(folder, 0) + 1
        placement[operation_id] = (folder, counters[folder] * 1000)
    requests: dict[str, list[_FolderEntry]] = {
        folder: [] for folder in FOLDER_ORDER
    }
    seen: set[str] = set()
    for path, method, tag, operation in _iter_operations(document):
        operation_id = str(operation.get("operationId"))
        if operation_id not in placement:
            msg = f"для операции {operation_id} нет строки в RUN_ORDER"
            raise GenerationError(msg)
        folder, order = placement[operation_id]
        if folder != tag:
            msg = (
                f"операция {operation_id}: тег контракта {tag!r} не"
                f" совпадает с папкой {folder!r}"
            )
            raise GenerationError(msg)
        if operation_id in seen:
            msg = f"операция {operation_id} встречается в бандле дважды"
            raise GenerationError(msg)
        seen.add(operation_id)
        name = _safe_name(str(operation.get("summary", operation_id)).strip())
        request, examples = _build_request(
            document=document,
            path=path,
            method=method,
            name=name,
            order=order,
            operation=operation,
        )
        requests[folder].append((name, request, examples))

    files: dict[Path, str] = {
        files_root / ".resources" / "definition.yaml": _dump_yaml(
            _root_definition()
        )
    }
    for folder_index, folder in enumerate(FOLDER_ORDER, start=1):
        folder_dir = files_root / folder
        files[folder_dir / ".resources" / "definition.yaml"] = _dump_yaml(
            _folder_definition(
                FOLDER_DESCRIPTIONS.get(folder, ""), folder_index * 1000
            )
        )
        for name, request, examples in requests[folder]:
            files[folder_dir / f"{name}.request.yaml"] = _dump_yaml(request)
            examples_dir = (
                folder_dir / ".resources" / f"{name}.resources" / "examples"
            )
            for example_index, example in enumerate(examples, start=1):
                example_name = _safe_name(example["name"])
                files[examples_dir / f"{example_name}.example.yaml"] = (
                    _dump_yaml(
                        {
                            "$kind": "http-example",
                            "request": example["request"],
                            "response": example["response"],
                            "order": example_index * 1000,
                        }
                    )
                )
    return files
