"""Property-based тесты автосвязки параметров (drf.wiring, hypothesis).

Стратегии собирают случайные, но валидные по конвенции комбинации
"операция + сигнатура сервиса" и проверяют: каждый параметр получает
ровно один источник (kind/needs_missing - по конвенции), зарезервированные
имена (actor/viewer/user/current_token) никогда не попадают в query/path,
а любое отклонение от конвенции - громкий ValueError, никогда тихий None.
"""

from dataclasses import dataclass
from typing import Any, Final

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from contract_codegen.drf.wiring import (
    ACTOR_PARAMS,
    WiredCall,
    WiredParam,
    wire_call_args,
)
from contract_codegen.universal.introspect import ServiceMethod

MAX_EXAMPLES: Final = 50
PROPERTY: Final = settings(max_examples=MAX_EXAMPLES, deadline=None)

QUERY_POOL: Final = ("limit", "page", "search", "tag", "format")
PATH_POOL: Final = ("id", "slug")
BODY_PROPS: Final = ("title", "amount", "vegan")
HEADS: Final = ("command", "payload")
JUNK_PARAMS: Final = ("mystery_arg", "unknown_thing")
BODY_NAME: Final = "ItemIn"
_QUERY_KINDS: Final = ("plain", "default", "array", "array_default")
_POISON_KINDS: Final = (
    "reserved",
    "clash",
    "unknown",
    "payload_no_body",
    "command_no_input",
    "uncovered",
    "body_unconsumed",
)


@dataclass(frozen=True)
class _Scenario:
    """Сценарий автосвязки: тело, query/path-параметры, сигнатура метода."""

    body: str | None
    query: tuple[tuple[str, dict[str, Any]], ...]
    path: tuple[str, ...]
    auth: str
    params: tuple[str, ...]
    body_required: tuple[str, ...] = ()


@st.composite
def _query_schema(draw: st.DrawFn) -> dict[str, Any]:
    """Схема query-параметра: plain/default/array(+default)."""
    kind = draw(st.sampled_from(_QUERY_KINDS))
    if kind == "plain":
        return {"type": "integer"}
    if kind == "default":
        return {
            "type": "string",
            "default": draw(st.sampled_from(("asc", "desc"))),
            "minLength": 1,
        }
    items = {"type": "array", "items": {"type": "integer"}}
    return {**items, "default": []} if kind == "array_default" else items


@st.composite
def _query_params(draw: st.DrawFn) -> tuple[tuple[str, dict[str, Any]], ...]:
    """Уникальные query-параметры со случайными схемами."""
    names = sorted(draw(st.sets(st.sampled_from(QUERY_POOL), max_size=3)))
    return tuple((name, draw(_query_schema())) for name in names)


@st.composite
def _path_params(
    draw: st.DrawFn,
    query_names: frozenset[str],
) -> tuple[str, ...]:
    """Path-параметры, не пересекающиеся с query по именам."""
    pool = tuple(name for name in PATH_POOL if name not in query_names)
    if not pool:
        return ()
    return tuple(sorted(draw(st.sets(st.sampled_from(pool), max_size=2))))


@st.composite
def _ok_scenarios(draw: st.DrawFn) -> _Scenario:
    """Валидный по конвенции сценарий: wire_call_args обязан succeed."""
    query = draw(_query_params())
    query_names = frozenset(name for name, _ in query)
    path = draw(_path_params(query_names))
    has_body = draw(st.booleans())
    has_input = bool(query) or bool(path)
    if has_body:
        head = draw(st.sampled_from(HEADS))
    elif has_input:
        head = draw(st.sampled_from(("none", "command")))
    else:
        head = "none"
    actors = tuple(
        draw(st.lists(st.sampled_from(sorted(ACTOR_PARAMS)), max_size=2)),
    )
    covered = query_names | set(path)
    others = () if head == "command" else tuple(sorted(covered))
    params = (*((head,) if head != "none" else ()), *actors, *others)
    return _Scenario(
        body=BODY_NAME if has_body else None,
        query=query,
        path=path,
        auth=draw(st.sampled_from(("required", "public"))),
        params=params,
        body_required=tuple(
            sorted(draw(st.sets(st.sampled_from(BODY_PROPS), max_size=2))),
        ),
    )


@st.composite
def _broken_scenarios(draw: st.DrawFn) -> tuple[_Scenario, str]:
    """(сценарий-нарушение, фрагмент сообщения об ошибке автосвязки)."""
    auth = draw(st.sampled_from(("required", "public")))
    poison = draw(st.sampled_from(_POISON_KINDS))
    body: str | None = None
    query: tuple[tuple[str, dict[str, Any]], ...] = ()
    path: tuple[str, ...] = ()
    params: tuple[str, ...] = ()
    fragment = ""
    if poison == "reserved":
        reserved = draw(st.sampled_from(sorted(ACTOR_PARAMS)))
        if draw(st.booleans()):
            query = ((reserved, {"type": "integer"}),)
        else:
            path = (reserved,)
        fragment = "зарезервированными именами"
    elif poison == "clash":
        name = draw(st.sampled_from(QUERY_POOL))
        query = ((name, {"type": "integer"}),)
        path = (name,)
        fragment = "одно имя у query и path"
    elif poison == "unknown":
        params = (draw(st.sampled_from(JUNK_PARAMS)),)
        fragment = "не связывается"
    elif poison == "payload_no_body":
        params = ("payload",)
        fragment = "payload не нужен"
    elif poison == "command_no_input":
        params = ("command",)
        fragment = "command не нужен"
    elif poison == "uncovered":
        name = draw(st.sampled_from(QUERY_POOL))
        query = ((name, {"type": "integer"}),)
        fragment = "не потреблены параметры"
    else:
        body = BODY_NAME
        fragment = "тело запроса не потреблено"
    return _Scenario(body, query, path, auth, params), fragment


def _needs_missing(schema: dict[str, Any]) -> bool:
    """Query-параметр без default и не массивный -> Unset-поле команды."""
    return "default" not in schema and schema.get("type") != "array"


def _body_params(scenario: _Scenario) -> list[WiredParam]:
    """Поля тела: needs_missing = свойство не в required."""
    return [
        WiredParam(prop, "body", prop not in scenario.body_required)
        for prop in BODY_PROPS
    ]


def _expected_params(scenario: _Scenario) -> tuple[WiredParam, ...]:
    """data_params по конвенции из документации contract_codegen.drf.wiring."""
    expected: list[WiredParam] = []
    query_map = dict(scenario.query)
    for name in scenario.params:
        if name == "command":
            if scenario.body:
                expected.extend(_body_params(scenario))
            expected.extend(
                WiredParam(query_name, "query", _needs_missing(schema))
                for query_name, schema in scenario.query
            )
            expected.extend(
                WiredParam(path_name, "path") for path_name in scenario.path
            )
        elif name == "payload":
            if scenario.body:
                expected.extend(_body_params(scenario))
        elif name in ACTOR_PARAMS:
            continue
        elif name in query_map:
            expected.append(
                WiredParam(name, "query", _needs_missing(query_map[name])),
            )
        else:
            expected.append(WiredParam(name, "path"))
    return tuple(expected)


def _expected_actor(name: str, auth: str) -> str:
    """Режим актора по конвенции drf.wiring для одного actor-параметра."""
    if name == "user":
        return "auth"
    if name == "actor":
        return "auth" if auth == "required" else "anon"
    return "anon"


def _spec(scenario: _Scenario) -> dict[str, Any]:
    """Минимальная спека: компоненты тела (или пустая)."""
    if scenario.body is None:
        return {}
    body_schema = {
        "type": "object",
        "properties": {prop: {"type": "string"} for prop in BODY_PROPS},
        "required": list(scenario.body_required),
    }
    return {"components": {"schemas": {BODY_NAME: body_schema}}}


def _op(scenario: _Scenario) -> dict[str, Any]:
    """Операция в формате генератора (spec.op_parameters -> emit)."""
    return {
        "op": "checkOp",
        "auth": scenario.auth,
        "body": scenario.body,
        "query_params": [
            {"name": name, "schema": schema} for name, schema in scenario.query
        ],
        "path_params": [
            {"name": name, "schema": {"type": "string"}}
            for name in scenario.path
        ],
        "service_method": "run",
    }


def _method(scenario: _Scenario) -> ServiceMethod:
    """Сигнатура метода сервиса из сценария."""
    return ServiceMethod(
        name="run",
        module="svc",
        service="Svc",
        params=scenario.params,
    )


@PROPERTY
@given(scenario=_ok_scenarios())
def test_wire_resolves_every_param_exactly_once(scenario: _Scenario) -> None:
    """Каждый параметр получает ровно один источник или громкую ошибку."""
    wired = wire_call_args(_spec(scenario), _op(scenario), _method(scenario))
    assert isinstance(wired, WiredCall)
    assert wired.data_params == _expected_params(scenario)

    names = [param.name for param in wired.data_params]
    assert len(names) == len(set(names))

    actor_params = [name for name in scenario.params if name in ACTOR_PARAMS]
    if not actor_params:
        assert wired.actor is None
    elif len(actor_params) == 1:
        assert wired.actor == _expected_actor(actor_params[0], scenario.auth)
    else:
        assert wired.actor in ("auth", "anon")


@PROPERTY
@given(data=_broken_scenarios())
def test_wire_fails_loudly_on_convention_violations(
    data: tuple[_Scenario, str],
) -> None:
    """Любое отклонение от конвенции - ValueError, никогда тихий результат."""
    scenario, fragment = data
    with pytest.raises(ValueError, match=fragment):
        wire_call_args(_spec(scenario), _op(scenario), _method(scenario))
