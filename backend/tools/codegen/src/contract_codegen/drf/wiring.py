"""Связка "параметры метода сервиса -> данные команды + тип актора".

Единственный источник правды - сигнатура метода (gen.introspect).
Правила по имени параметра:

- ``command``       <- все поля тела, query и path операции сразу
- ``payload``       <- все поля тела ``parsed_body`` (тело запроса; ровно одно)
- ``actor``         <- Actor по auth-режиму операции: ``AUTH_REQUIRED`` ->
                      ``AuthActor``, иначе ``AnonActor``
- ``user``          <- явный ``AuthActor`` (независимо от режима)
- ``viewer``        <- явный ``AnonActor``
- ``current_token`` <- явный ``AnonActor``
- прочие            <- одноимённый query/path-параметр; query без default
                      (Unset-поле структуры) помечается ``needs_missing=True``

Каждый параметр метода обязан получить источник, каждый query/path
параметр операции и тело - быть потреблёнными. Отступление - ошибка
генерации с явным именем параметра.
"""

from dataclasses import dataclass
from typing import Any, Literal

from contract_codegen.universal.introspect import ServiceMethod
from contract_codegen.universal.spec import AUTH_REQUIRED, resolve_ref

ACTOR_PARAMS: frozenset[str] = frozenset(
    {"actor", "viewer", "user", "current_token"}
)

ParamKind = Literal["body", "query", "path"]
ActorMode = Literal["auth", "anon"]


@dataclass(frozen=True)
class WiredParam:
    """Одно поле данных будущей сервисной команды."""

    name: str
    kind: ParamKind
    needs_missing: bool = False


@dataclass(frozen=True)
class WiredCall:
    """Результат связки: поля данных и режим актора (None - без actor)."""

    data_params: tuple[WiredParam, ...]
    actor: ActorMode | None


def wire_call_args(
    spec: dict[str, Any],
    op: dict[str, Any],
    method: ServiceMethod,
) -> WiredCall:
    """Описывает поля команды и актор для вызова сервиса из контроллера."""
    query_names = {p["name"] for p in op["query_params"]}
    unset_query = _unset_query_names(spec, op)
    path_names = {p["name"] for p in op["path_params"]}
    _assert_no_name_clashes(op, method, query_names, path_names)

    data_params: list[WiredParam] = []
    actor: ActorMode | None = None
    consumed_query: set[str] = set()
    consumed_path: set[str] = set()
    payload_bound = False

    for name in method.params:
        if name == "command":
            if not (op["body"] or query_names or path_names):
                _fail(
                    op,
                    method,
                    "command не нужен - у операции нет входных данных",
                )
            data_params.extend(_body_params(spec, op))
            payload_bound = bool(op["body"])
            data_params.extend(
                WiredParam(p["name"], "query", p["name"] in unset_query)
                for p in op["query_params"]
            )
            consumed_query |= query_names
            data_params.extend(
                WiredParam(p["name"], "path") for p in op["path_params"]
            )
            consumed_path |= path_names
        elif name == "payload":
            if not op["body"]:
                _fail(
                    op, method, "payload не нужен - тело запроса отсутствует"
                )
            payload_bound = True
            data_params.extend(_body_params(spec, op))
        elif name in ACTOR_PARAMS:
            actor = _resolve_actor(name, op["auth"], actor)
        elif name in query_names:
            consumed_query.add(name)
            data_params.append(WiredParam(name, "query", name in unset_query))
        elif name in path_names:
            consumed_path.add(name)
            data_params.append(WiredParam(name, "path"))
        else:
            _fail(op, method, f"параметр {name!r} не связывается ни с чем")

    if op["body"] and not payload_bound:
        _fail(op, method, "тело запроса не потреблено - нет параметра payload")
    if unconsumed := (query_names - consumed_query) | (
        path_names - consumed_path
    ):
        _fail(
            op,
            method,
            f"не потреблены параметры операции: {sorted(unconsumed)}",
        )
    return WiredCall(data_params=tuple(data_params), actor=actor)


def _body_params(
    spec: dict[str, Any],
    op: dict[str, Any],
) -> list[WiredParam]:
    """Разворачивает свойства схемы тела запроса в список WiredParam."""
    if not op["body"]:
        return []
    body_schema = spec["components"]["schemas"][op["body"]]
    required = set(body_schema.get("required", []))
    return [
        WiredParam(prop, "body", prop not in required)
        for prop in body_schema.get("properties", {})
    ]


def _resolve_actor(
    name: str,
    auth: str,
    current: ActorMode | None,
) -> ActorMode:
    """Определяет режим актора по имени параметра и security операции."""
    if name == "user":
        return "auth"
    if name == "actor":
        return "auth" if auth == AUTH_REQUIRED else "anon"
    return current or "anon"


def _assert_no_name_clashes(
    op: dict[str, Any],
    method: ServiceMethod,
    query_names: set[str],
    path_names: set[str],
) -> None:
    """Имя из ACTOR_PARAMS не идёт в query/path; query и path не совпадут."""
    if clashes := (query_names | path_names) & ACTOR_PARAMS:
        _fail(
            op,
            method,
            f"query/path-параметры с зарезервированными именами:"
            f" {sorted(clashes)} - переименуйте в спеке",
        )
    if both := query_names & path_names:
        _fail(
            op,
            method,
            f"одно имя у query и path параметров: {sorted(both)}"
            " - переименуйте в спеке",
        )


def _unset_query_names(
    spec: dict[str, Any],
    op: dict[str, Any],
) -> set[str]:
    """Query-параметры без default и не-массивные -> Unset-поля структуры."""
    result: set[str] = set()
    for parameter in op["query_params"]:
        schema = resolve_ref(spec, parameter["schema"])
        if schema.get("type") == "array":
            continue
        if "default" not in schema:
            result.add(parameter["name"])
    return result


def _fail(op: dict[str, Any], method: ServiceMethod, problem: str) -> None:
    """Ошибка автосвязки: сигнатура сервиса или спека вне конвенции."""
    msg = (
        f"{op['op']} -> {method.service}.{op['service_method']}: {problem}."
        " Автосвязка идёт по конвенции имён (gen.wiring) - приведите"
        " сигнатуру сервиса или спеку к конвенции"
    )
    raise ValueError(msg)
