"""Генерация Postman-коллекции из контракта API.

Читает собранный бандл ``postman/specs/openapi.yaml`` и записывает
мультифайловую коллекцию Postman v3 (YAML, «Local View») в
``postman/collections/foodgram/``. Коллекция полностью выводится из
контракта: по одной папке на тег, по одному запросу на операцию, имя
запроса равно summary операции, тело и query-параметры берутся из
примеров контракта (``$ref`` разрешаются по компонентам бандла),
примеры ответов строятся из примеров success-ответа и общих компонентов
ошибок (BadRequest, Unauthorized, ...).

Поверх контрактных данных генератор добавляет то, чего в контракте нет
и быть не должно: переменные тестового пользователя, сохранение токена
после входа, подстановку path-значений (``{{recipeId}}``,
``{{userId}}``) и служебные скрипты, благодаря которым коллекцию можно
прогнать сверху вниз против живого стенда. Скрипты используют
``pm.sendRequest`` для вспомогательных вызовов (загрузка файла в
хранилище после presign, подбор id ингредиентов, свежий токен перед
выходом) - сами запросы коллекции при этом остаются по одному на
операцию контракта.

Порядок папок и запросов подобран так, чтобы автопрогон проходил
целиком: сначала регистрация тестового пользователя (Users), потом
вход (Auth), затем остальные группы. Запросы «Подтвердить email» и
«Установить новый пароль по ссылке» требуют одноразовый токен из
письма; в автопрогоне с пустым ``confirmToken`` они проверяют оба
задокументированных исхода (204 или 400).

Вывод детерминирован: без идентификаторов и меток времени, порядок
ключей фиксирован, файлы пишутся в UTF-8 с LF. Сторонние файлы внутри
``postman/collections/foodgram/`` удаляются при записи и считаются
расхождением в режиме ``--check``.

Запуск:
    python -m scripts.postman_collection          # записать коллекцию
    python -m scripts.postman_collection --check  # сверить без записи

Код возврата: 0 - записано или совпадает, 1 - расхождение или ошибка.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

BACKEND_ROOT: Path = Path(__file__).resolve().parents[1]
REPO_ROOT: Path = BACKEND_ROOT.parent
BUNDLE_PATH: Path = REPO_ROOT / "postman" / "specs" / "openapi.yaml"
COLLECTION_DIR: Path = REPO_ROOT / "postman" / "collections" / "foodgram"

METHODS: tuple[str, ...] = ("get", "post", "put", "patch", "delete")

#: Теги бандла, попадающие в коллекцию, в порядке папок. Auth стоит
#: первым: вход готовит apiKey для всех защищённых запросов.
FOLDER_ORDER: tuple[str, ...] = (
    "Auth",
    "Users",
    "Subscriptions",
    "Mailings",
    "Uploads",
    "Recipes",
    "Ingredients",
    "Tags",
)

FOLDER_DESCRIPTIONS: dict[str, str] = {
    "Users": (
        "Регистрация, профили, аватар, пароль и письма"
        " (подтверждение email, сброс пароля)."
    ),
    "Auth": "Вход по email и выход (выход удаляет только текущий токен).",
    "Subscriptions": "Подписки на авторов и лента их рецептов.",
    "Mailings": "Отписка от массовых рассылок по токену из письма.",
    "Uploads": "Presigned-загрузка файлов в хранилище.",
    "Recipes": (
        "Рецепты: список, создание, обновление, избранное, корзина,"
        " PDF, ссылка."
    ),
    "Ingredients": "Справочник ингредиентов: поиск и get-or-create.",
    "Tags": "Теги: список и get-or-create.",
}

#: Порядок запросов внутри папки: (тег, operationId).
RUN_ORDER: tuple[tuple[str, str], ...] = (
    ("Auth", "login"),
    ("Auth", "logout"),
    ("Users", "registerUser"),
    ("Users", "listUsers"),
    ("Users", "getUser"),
    ("Users", "getCurrentUser"),
    ("Users", "updateMe"),
    ("Users", "updateAvatar"),
    ("Users", "deleteAvatar"),
    ("Users", "changePassword"),
    ("Users", "resetPassword"),
    ("Users", "confirmEmail"),
    ("Users", "resendEmailConfirm"),
    ("Users", "resetPasswordConfirm"),
    ("Subscriptions", "subscribe"),
    ("Subscriptions", "listSubscriptions"),
    ("Subscriptions", "unsubscribe"),
    ("Mailings", "unsubscribeFromMailings"),
    ("Uploads", "createPresignedUpload"),
    ("Recipes", "listRecipes"),
    ("Recipes", "createRecipe"),
    ("Recipes", "getRecipe"),
    ("Recipes", "updateRecipe"),
    ("Recipes", "addFavorite"),
    ("Recipes", "removeFavorite"),
    ("Recipes", "addToShoppingCart"),
    ("Recipes", "removeFromShoppingCart"),
    ("Recipes", "getRecipeLink"),
    ("Recipes", "downloadShoppingCart"),
    ("Recipes", "deleteRecipe"),
    ("Ingredients", "searchIngredients"),
    ("Ingredients", "createIngredient"),
    ("Tags", "listTags"),
    ("Tags", "createTag"),
)

#: Переменные корневого определения. Значения по умолчанию позволяют
#: открыть любой запрос отдельно; автопрогон перезаписывает их скриптами.
COLLECTION_VARIABLES: dict[str, str] = {
    "baseUrl": "http://localhost",
    "apiKey": "",
    # Пользователь, от которого выполняется вход и все защищённые запросы.
    "runnerEmail": "postman-runner@foodgram.test",
    "runnerPassword": "Postman-12345",
    "runnerUsername": "postman-runner",
    "runnerFirstName": "Постман",
    "runnerLastName": "Раннер",
    # Пользователь, создаваемый запросом "Регистрация" (email уникален).
    "testEmail": "postman-user@foodgram.test",
    "testPassword": "Postman-12345",
    "testUsername": "postman-user",
    "testFirstName": "Иван",
    "testLastName": "Тестов",
    "confirmToken": "",
    "userId": "42",
    "recipeId": "7",
    "imageKey": "",
    "avatarKey": "",
    "ingredientId1": "1",
    "ingredientId2": "2",
    "ingredientId3": "3",
    "myId": "",
    "originalApiKey": "",
}

ROOT_DESCRIPTION = """\
Коллекция сгенерирована из контракта postman/specs/openapi.yaml
(python -m scripts.postman_collection, см. backend/scripts): одна папка
на тег контракта, один запрос на каждую операцию API, имена и тела
запросов взяты из контракта.

Переменные (в Postman меняются в свойствах коллекции, при запуске
через CLI передаются флагом --env-var имя=значение):
- baseUrl - адрес API, по умолчанию http://localhost; локальный стенд
  работает на http://localhost:8000.
- apiKey - значение заголовка Authorization в форме
  "Token <auth_token>". Заполняется автоматически после запроса "Вход".
- runnerEmail, runnerPassword, runnerUsername, runnerFirstName,
  runnerLastName - данные пользователя, от которого выполняется вход;
  перед входом скрипт запроса "Вход" регистрирует его, если такого
  email ещё нет.
- testEmail, testPassword, testUsername, testFirstName, testLastName -
  данные второго пользователя, создаваемого запросом "Регистрация".
- userId, recipeId - значения path-параметров; при прогоне всей
  коллекции подставляются автоматически (Список пользователей и
  Создать рецепт сохраняют реальные id).
- imageKey, avatarKey - ключи объектов в хранилище; заполняются
  скриптами после presign и служебной загрузки файла.
- confirmToken - одноразовый токен из письма (подтверждение email или
  сброс пароля). В автопрогоне пуст: соответствующие запросы проверяют
  задокументированный ответ 400.

Прогон сверху вниз создаёт двух тестовых пользователей, один рецепт,
избранное, корзину и подписку. После прогона удалите тестовые данные:
postman/clear_db.sh (он удаляет пользователей с фиксированными
именами, включая postman-runner и postman-user, и созданные ими
ингредиенты и теги).

Загрузка файла: "Получить presigned PUT URL" возвращает upload_url и
object_key; файл заливается на upload_url методом PUT с Content-Type,
равным content_type из presign, и без заголовка Authorization; затем
object_key передаётся как image_key / avatar_key / upload_key.
Скрипты коллекции выполняют presign и загрузку автоматически перед
"Создать рецепт" и "Обновить аватар".
"""

#: Поля тела запроса, заменяемые на переменные (строковые значения).
BODY_VARS: dict[str, dict[str, str]] = {
    "login": {
        "email": "{{runnerEmail}}",
        "password": "{{runnerPassword}}",
    },
    "registerUser": {
        "email": "{{testEmail}}",
        "password": "{{testPassword}}",
        "username": "{{testUsername}}",
        "first_name": "{{testFirstName}}",
        "last_name": "{{testLastName}}",
    },
    "changePassword": {
        "current_password": "{{runnerPassword}}",
        "new_password": "{{runnerPassword}}",
    },
    "resetPassword": {"email": "{{testEmail}}"},
    "confirmEmail": {"token": "{{confirmToken}}"},
    "resendEmailConfirm": {"email": "{{testEmail}}"},
    "resetPasswordConfirm": {
        "token": "{{confirmToken}}",
        "new_password": "{{testPassword}}",
    },
    "updateAvatar": {"avatar_key": "{{avatarKey}}"},
    "createRecipe": {"image_key": "{{imageKey}}"},
}

#: Числовые поля тела, заменяемые на переменные без кавычек:
#: operationId -> (секция массива, индекс, имя переменной).
NUMERIC_BODY_VARS: dict[str, tuple[tuple[str, int, str], ...]] = {
    "createRecipe": (
        ("ingredients", 0, "ingredientId1"),
        ("ingredients", 1, "ingredientId2"),
        ("ingredients", 2, "ingredientId3"),
    ),
}

#: Path-параметры контракта, заменяемые на переменные коллекции.
PATH_VARS: dict[str, str] = {
    "user_id": "{{userId}}",
    "recipe_id": "{{recipeId}}",
}

#: Accept для ответов не с JSON (по media type success-ответа).
ACCEPT_BY_MEDIA_TYPE: dict[str, str] = {"application/pdf": "application/pdf"}

#: Границы success-кодов и порог клиентских ошибок (для примеров).
SUCCESS_MIN = 200
SUCCESS_MAX = 300
CLIENT_ERROR_MIN = 400
THROTTLED_CODE = 429

STATUS_TEXT: dict[int, str] = {
    200: "OK",
    201: "Created",
    204: "No Content",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    422: "Unprocessable Entity",
    429: "Too Many Requests",
}

#: Имена примеров-ошибок по коду (соответствуют общим компонентам).
ERROR_EXAMPLE_NAME: dict[int, str] = {
    400: "Ошибка валидации (400)",
    401: "Не авторизован (401)",
    403: "Нет прав (403)",
    404: "Не найдено (404)",
    422: "Ответ не совпал с ResponseSpec (422)",
    429: "Слишком много попыток (429)",
}

#: Тело 429: у компонента TooManyRequests примера в контракте нет.
TOO_MANY_REQUESTS_BODY: dict[str, Any] = {
    "detail": [
        {
            "msg": "Слишком много попыток, повторите позже.",
            "type": "throttled",
        },
    ],
}

#: Картинки 1x1 px для служебных PUT в хранилище (содержимое не
#: проверяется, объект должен просто существовать).
PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8"
    "z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
JPEG_BASE64 = (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAUDBAQEAwUEBAQFBQUGBwwIBwcHBw8L"
    "CwkMEQ8SEhEPERETFhwXExQaFRERGCEYGh0dHx8fExciJCIeJBweHx7/2wBDAQU"
    "FBQcGBw4ICA4eFBEUHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4"
    "eHh4eHh4eHh4eHh4eHh7/wAARCAABAAEDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQE"
    "AAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRI"
    "hMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk"
    "6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5i"
    "ZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6er"
    "x8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREA"
    "AgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAV"
    "YnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hp"
    "anN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPE"
    "xcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDj"
    "aKKK/OT91P/Z"
)

#: Коды успеха для проверок скриптами; для подтверждения email и сброса
#: пароля допустим и 400 (в автопрогоне токен из письма отсутствует).
ASSERTED_STATUS: dict[str, tuple[int, ...]] = {
    "login": (200,),
    "logout": (204,),
    "registerUser": (201, 429),
    "listUsers": (200,),
    "getUser": (200,),
    "getCurrentUser": (200,),
    "updateMe": (200,),
    "updateAvatar": (200,),
    "deleteAvatar": (204,),
    "changePassword": (204,),
    "resetPassword": (204, 429),
    "confirmEmail": (204, 400),
    "resendEmailConfirm": (204, 429),
    "resetPasswordConfirm": (204, 400),
    "subscribe": (201,),
    "listSubscriptions": (200,),
    "unsubscribe": (204,),
    "unsubscribeFromMailings": (204,),
    "createPresignedUpload": (200,),
    "listRecipes": (200,),
    "createRecipe": (201,),
    "getRecipe": (200,),
    "updateRecipe": (200,),
    "addFavorite": (201,),
    "removeFavorite": (204,),
    "addToShoppingCart": (201,),
    "removeFromShoppingCart": (204,),
    "getRecipeLink": (200,),
    "downloadShoppingCart": (200,),
    "deleteRecipe": (204,),
    "searchIngredients": (200,),
    "createIngredient": (201,),
    "listTags": (200,),
    "createTag": (201,),
}


class GenerationError(Exception):
    """Громкая ошибка генерации (сообщение по-русски)."""


@dataclass(frozen=True)
class _RequestPlan:
    """Данные запроса, общие для файла запроса и его примеров."""

    url: str
    method: str
    headers: dict[str, str]
    body: Any


#: Запись папки: имя запроса, файл запроса, его сохранённые примеры.
_FolderEntry = tuple[str, dict[str, Any], list[dict[str, Any]]]


def _resolve_ref(document: Mapping[str, Any], ref: str) -> Any:
    """Разрешает локальную ссылку бандла вида #/components/schemas/Name."""
    if not ref.startswith("#/"):
        msg = f"ожидалась локальная ссылка бандла, получено: {ref!r}"
        raise GenerationError(msg)
    node: Any = document
    for token in ref[2:].split("/"):
        if not isinstance(node, Mapping) or token not in node:
            msg = f"ссылка {ref!r} не разрешается в бандле"
            raise GenerationError(msg)
        node = node[token]
    return node


def _resolve(node: Any, document: Mapping[str, Any]) -> Any:
    """Спускается по цепочке $ref до обычного узла."""
    seen: set[str] = set()
    while isinstance(node, Mapping) and "$ref" in node:
        ref = str(node["$ref"])
        if ref in seen:
            msg = f"циклическая ссылка {ref!r}"
            raise GenerationError(msg)
        seen.add(ref)
        node = _resolve_ref(document, ref)
    return node


def _pick_example(schema: Mapping[str, Any]) -> Any:
    """Пример схемы: `example` или первый из `examples`."""
    if "example" in schema:
        return schema["example"]
    examples = schema.get("examples")
    if isinstance(examples, list) and examples:
        return examples[0]
    if isinstance(examples, Mapping) and examples:
        first = next(iter(examples.values()))
        if isinstance(first, Mapping) and "value" in first:
            return first["value"]
        return first
    return None


def _resolved_example(schema: Any, document: Mapping[str, Any]) -> Any:
    """Пример схемы с учётом $ref на компонент."""
    resolved = _resolve(schema, document)
    if isinstance(resolved, Mapping):
        return _pick_example(resolved)
    return None


def _iter_operations(
    document: Mapping[str, Any],
) -> Iterator[tuple[str, str, str, Mapping[str, Any]]]:
    """Проходит по бандлу: (путь, метод, тег, операция)."""
    paths = document.get("paths", {})
    for path, path_item in paths.items():
        if not isinstance(path_item, Mapping):
            continue
        for method in METHODS:
            operation = path_item.get(method)
            if isinstance(operation, Mapping):
                tags = operation.get("tags") or []
                tag = str(tags[0]) if tags else ""
                yield str(path), method, tag, operation


def _operation_of(
    document: Mapping[str, Any], operation_id: str
) -> tuple[str, str, Mapping[str, Any]]:
    """(путь, метод, операция) по operationId; ошибка, если нет."""
    for path, method, _tag, operation in _iter_operations(document):
        if str(operation.get("operationId")) == operation_id:
            return path, method, operation
    msg = f"операция {operation_id} не найдена в бандле"
    raise GenerationError(msg)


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
        placeholder = "{" + name + "}"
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
    if operation.get("security", []) == []:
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


def _assert_status(summary: str, codes: Sequence[int]) -> str:
    """Код проверки статуса после ответа (+ допустимые варианты)."""
    expected = " или ".join(str(code) for code in codes)
    codes_js = ", ".join(str(code) for code in codes)
    return "\n".join(
        [
            f'pm.test("{summary}: статус {expected}", function () {{',
            f"    pm.expect([{codes_js}]).to.include(pm.response.code);",
            "});",
        ]
    )


def _login_after(summary: str) -> str:
    return "\n".join(
        [
            _assert_status(summary, [200]),
            "if (pm.response.code === 200) {",
            "    pm.collectionVariables.set(",
            '        "apiKey",',
            '        "Token " + pm.response.json().auth_token,',
            "    );",
            "}",
        ]
    )


def _register_after(summary: str) -> str:
    return "\n".join(
        [
            _assert_status(summary, [201]),
            "if (pm.response.code === 201) {",
            "    pm.collectionVariables.set(",
            '        "myId",',
            "        String(pm.response.json().id),",
            "    );",
            "}",
        ]
    )


def _list_users_after(summary: str) -> str:
    return "\n".join(
        [
            _assert_status(summary, [200]),
            "if (pm.response.code !== 200) { return; }",
            "const list = pm.response.json().page.object_list;",
            'const myId = Number(pm.variables.get("myId"));',
            "const foreign = list.find(function (item) {",
            "    return item.id !== myId;",
            "});",
            "if (foreign) {",
            '    pm.collectionVariables.set("userId", String(foreign.id));',
            "}",
        ]
    )


def _recipe_after(summary: str) -> str:
    return "\n".join(
        [
            _assert_status(summary, [201]),
            "if (pm.response.code === 201) {",
            "    pm.collectionVariables.set(",
            '        "recipeId",',
            "        String(pm.response.json().id),",
            "    );",
            "}",
        ]
    )


def _login_before() -> str:
    return "\n".join(
        [
            "// Если пользователя ещё нет (чистый стенд), создаём его",
            "// служебным запросом регистрации перед входом.",
            "pm.sendRequest({",
            '    url: pm.variables.get("baseUrl")',
            '        + "/api/v1/auth/token/login/",',
            '    method: "POST",',
            '    header: { "Content-Type": "application/json" },',
            '    body: { mode: "raw", raw: JSON.stringify({',
            '        email: pm.variables.get("runnerEmail"),',
            '        password: pm.variables.get("runnerPassword"),',
            "    }) },",
            "}, function (err, res) {",
            "    if (err || res.code !== 200) {",
            "        const vars = pm.variables;",
            "        pm.sendRequest({",
            '            url: vars.get("baseUrl") + "/api/v1/users/",',
            '            method: "POST",',
            '            header: { "Content-Type": "application/json" },',
            '            body: { mode: "raw", raw: JSON.stringify({',
            '                email: vars.get("runnerEmail"),',
            '                password: vars.get("runnerPassword"),',
            '                username: vars.get("runnerUsername"),',
            '                first_name: vars.get("runnerFirstName"),',
            '                last_name: vars.get("runnerLastName"),',
            "            }) },",
            "        }, function () {});",
            "    }",
            "});",
        ]
    )


def _logout_before() -> str:
    return "\n".join(
        [
            "// Выход инвалидирует только текущий токен. Получаем свежий",
            "// токен и выходим именно с ним, чтобы не рвать цепочку",
            "// последующих запросов: исходный сохраняем в originalApiKey",
            "// и возвращаем в afterResponse-скрипте.",
            "pm.collectionVariables.set(",
            '    "originalApiKey",',
            '    pm.variables.get("apiKey"),',
            ");",
            "pm.sendRequest({",
            '    url: pm.variables.get("baseUrl")',
            '        + "/api/v1/auth/token/login/",',
            '    method: "POST",',
            '    header: { "Content-Type": "application/json" },',
            '    body: { mode: "raw", raw: JSON.stringify({',
            '        email: pm.variables.get("runnerEmail"),',
            '        password: pm.variables.get("runnerPassword"),',
            "    }) },",
            "}, function (err, res) {",
            "    if (!err && res.code === 200) {",
            "        pm.collectionVariables.set(",
            '            "apiKey",',
            '            "Token " + res.json().auth_token,',
            "        );",
            "    }",
            "});",
        ]
    )


def _logout_after(summary: str) -> str:
    return "\n".join(
        [
            _assert_status(summary, [204]),
            "// Возвращаем исходный токен: свежий уже инвалидирован.",
            "pm.collectionVariables.set(",
            '    "apiKey",',
            '    pm.variables.get("originalApiKey"),',
            ");",
        ]
    )


def _presign_after(summary: str) -> str:
    return "\n".join(
        [
            _assert_status(summary, [200]),
            "if (pm.response.code !== 200) { return; }",
            "const data = pm.response.json();",
            'pm.collectionVariables.set("imageKey", data.object_key);',
            "// Заливаем байты картинки на upload_url: PUT без Authorization.",
            "pm.sendRequest({",
            "    url: data.upload_url,",
            '    method: "PUT",',
            '    header: { "Content-Type": "image/jpeg" },',
            f'    body: {{ mode: "raw", raw: atob("{JPEG_BASE64}") }},',
            "}, function () {});",
        ]
    )


def _avatar_before() -> str:
    return "\n".join(
        [
            "// Загружаем картинку аватара: presign, затем PUT файла в",
            "// хранилище (без Authorization, Content-Type = content_type).",
            "pm.sendRequest({",
            '    url: pm.variables.get("baseUrl")',
            '        + "/api/v1/uploads/presign/",',
            '    method: "POST",',
            "    header: {",
            '        "Content-Type": "application/json",',
            '        "Authorization": pm.variables.get("apiKey"),',
            "    },",
            '    body: { mode: "raw", raw: JSON.stringify({',
            '        purpose: "avatar",',
            '        content_type: "image/png",',
            "        size_bytes: 512",
            "    }) },",
            "}, function (err, res) {",
            "    if (err || res.code !== 200) { return; }",
            "    const data = res.json();",
            '    pm.collectionVariables.set("avatarKey", data.object_key);',
            "    pm.sendRequest({",
            "        url: data.upload_url,",
            '        method: "PUT",',
            '        header: { "Content-Type": "image/png" },',
            f'        body: {{ mode: "raw", raw: atob("{PNG_BASE64}") }},',
            "    }, function () {});",
            "});",
        ]
    )


def _ingredients_before() -> str:
    return "\n".join(
        [
            "// Подставляем реальные id ингредиентов из справочника стенда.",
            "pm.sendRequest({",
            '    url: pm.variables.get("baseUrl")',
            '        + "/api/v1/ingredients/?limit=3",',
            '    method: "GET",',
            "}, function (err, res) {",
            "    if (err || res.code !== 200) { return; }",
            "    const rows = res.json().page.object_list;",
            "    const names = [",
            '        "ingredientId1",',
            '        "ingredientId2",',
            '        "ingredientId3",',
            "    ];",
            "    rows.forEach(function (row, index) {",
            "        if (index < names.length) {",
            "            pm.collectionVariables.set(",
            "                names[index],",
            "                String(row.id),",
            "            );",
            "        }",
            "    });",
            "});",
        ]
    )


#: beforeRequest-скрипты: подготовка данных прогона перед запросом.
BEFORE_BUILDERS: dict[str, Callable[[], str]] = {
    "login": _login_before,
    "logout": _logout_before,
    "updateAvatar": _avatar_before,
    "createRecipe": _ingredients_before,
}

#: afterResponse-скрипты: проверка статуса плюс связывание данных
#: (сохранение токена, id пользователя и рецепта, ключа загрузки).
AFTER_BUILDERS: dict[str, Callable[[str], str]] = {
    "login": _login_after,
    "logout": _logout_after,
    "registerUser": _register_after,
    "listUsers": _list_users_after,
    "createRecipe": _recipe_after,
    "createPresignedUpload": _presign_after,
}

#: Пояснения к допустимым кодам, не равным стандартному успеху.
AFTER_NOTES: dict[str, str] = {
    "confirmEmail": (
        "// Токен в письме одноразовый; в автопрогоне confirmToken\n"
        "// пуст, поэтому допустимы оба задокументированных исхода.\n"
    ),
    "resetPasswordConfirm": (
        "// Токен в письме одноразовый; в автопрогоне confirmToken\n"
        "// пуст, поэтому допустимы оба задокументированных исхода.\n"
    ),
    "resetPassword": (
        "// 429 допустим: лимит писем на один email может быть\n"
        "// исчерпан предыдущими прогонами.\n"
    ),
    "registerUser": (
        "// 429 допустим: лимит регистраций может быть исчерпан\n"
        "// предыдущими прогонами с того же адреса.\n"
    ),
    "resendEmailConfirm": (
        "// 429 допустим: лимит повторных отправок может быть\n"
        "// исчерпан предыдущими прогонами.\n"
    ),
}


def _scripts_for(operation_id: str, summary: str) -> list[dict[str, str]]:
    """Скрипты запроса: проверки статуса и связывание данных прогона."""
    scripts: list[dict[str, str]] = []
    before = BEFORE_BUILDERS.get(operation_id)
    if before is not None:
        scripts.append(
            {
                "type": "beforeRequest",
                "language": "text/javascript",
                "code": before(),
            }
        )
    builder = AFTER_BUILDERS.get(operation_id)
    if builder is not None:
        after = builder(summary)
    else:
        after = _assert_status(summary, ASSERTED_STATUS[operation_id])
    note = AFTER_NOTES.get(operation_id)
    if note is not None:
        after = note + after
    scripts.append(
        {
            "type": "afterResponse",
            "language": "text/javascript",
            "code": after,
        }
    )
    return scripts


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


class _CollectionDumper(yaml.SafeDumper):
    """Дампер коллекции: алиасы запрещены, вложенные списки с отступом."""

    def ignore_aliases(self, data: Any) -> bool:
        return True

    def increase_indent(
        self, flow: bool = False, indentless: bool = False
    ) -> None:
        super().increase_indent(flow, False)


def _represent_str(dumper: _CollectionDumper, data: str) -> Any:
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_CollectionDumper.add_representer(str, _represent_str)


def _dump_yaml(data: Any) -> str:
    """Детерминированный YAML: порядок ключей как в переданном словаре."""
    return yaml.dump(
        data,
        Dumper=_CollectionDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=1000,
    )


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


def _relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def write_collection(
    files: Mapping[Path, str], files_root: Path = COLLECTION_DIR
) -> int:
    """Записывает файлы коллекции, удаляя сторонние файлы каталога."""
    expected = set(files)
    for child in sorted(files_root.rglob("*")):
        if child.is_file() and child not in expected:
            child.unlink()
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    for child in sorted(files_root.rglob("*"), reverse=True):
        if child.is_dir() and not any(child.iterdir()):
            child.rmdir()
    return len(files)


def check_collection(
    files: Mapping[Path, str], files_root: Path = COLLECTION_DIR
) -> str | None:
    """Сверяет файлы на диске с ожидаемыми; None - совпадают."""
    problems: list[str] = []
    for path, text in sorted(files.items()):
        if not path.is_file():
            problems.append(f"нет файла: {_relative(path)}")
            continue
        if path.read_bytes().decode("utf-8") != text:
            problems.append(f"отличается: {_relative(path)}")
    expected = set(files)
    for child in sorted(files_root.rglob("*")):
        if child.is_file() and child not in expected:
            problems.append(f"лишний файл: {_relative(child)}")
    if not problems:
        return None
    return "\n".join(["Коллекция отличается от сгенерированной:", *problems])


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа CLI: запись или проверка; возвращает код возврата."""
    parser = argparse.ArgumentParser(
        description=(
            "Генерирует postman/collections/foodgram из"
            " postman/specs/openapi.yaml"
        ),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="не писать файлы, только сверить с закоммиченными (для CI)",
    )
    args = parser.parse_args(argv)
    try:
        files = build_collection()
    except GenerationError as exc:
        print(f"Ошибка генерации коллекции: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Не удалось прочитать бандл: {exc}", file=sys.stderr)
        return 1
    if args.check:
        summary = check_collection(files)
        if summary is None:
            print(
                "Коллекция postman/collections/foodgram актуальна"
                " (совпадает с контрактом)"
            )
            return 0
        print(summary, file=sys.stderr)
        return 1
    try:
        written = write_collection(files)
    except OSError as exc:
        print(f"Не удалось записать коллекцию: {exc}", file=sys.stderr)
        return 1
    print(
        f"Коллекция записана: {_relative(COLLECTION_DIR)} ({written} файлов)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
