"""Property-based тесты маппинга JSON Schema -> Python (hypothesis).

Стратегии генерируют схемы строго из поддерживаемого
universal.pymap подмножества: примитивы (с format), массивы с
констрейнтами на элементах, enum, $ref на небольшой пул схем,
union'ы (type-список и anyOf/oneOf) без неоднозначных
для msgspec комбинаций (int|float и т.п.).

Ключевые свойства: детерминизм вывода, round-trip констрейнтов в
``msgspec.Meta``, валидность Meta-kwargs, собираемость сгенерированных
``Annotated[...]``-выражений в реальные typing-объекты (без eval),
``assert_supported`` пропускает ровно поддерживаемое подмножество
и громко падает на allOf/not/patternProperties на любой глубине.
"""

import ast
import datetime
import re
from decimal import Decimal
from typing import Annotated, Any, Final, Literal
from uuid import UUID

import msgspec
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from contract_codegen.universal.pymap import (
    NumericConstants,
    annotated_type,
    assert_supported,
    meta_kwargs,
    py_type,
    valid_pattern,
)

MAX_EXAMPLES: Final = 60
PROPERTY: Final = settings(max_examples=MAX_EXAMPLES, deadline=None)

_JSON_TYPES: Final = ("string", "integer", "number", "boolean", "object")

_REF_TARGETS: Final[dict[str, dict[str, Any]]] = {
    "Tag": {"type": "object", "properties": {}},
    "Recipe": {"type": "object", "properties": {}},
    "IngredientMeta": {"type": "string", "minLength": 2},
}

_FORMATS: Final[dict[str, tuple[str, ...]]] = {
    "string": (
        "binary",
        "byte",
        "date-time",
        "date",
        "time",
        "duration",
        "uuid",
    ),
    "number": ("decimal",),
}

_PATTERN_POOL: Final = (
    "^[a-z]+$",
    r"^\d{1,5}$",
    "^(foo|bar|baz)$",
    "^[A-Z][a-zA-Z0-9_]*$",
    "^[а-яё ]+$",
)

_WRAPPER_KINDS: Final = (
    "root",
    "property",
    "items",
    "additional",
    "variant",
)

_META_ARGS: Final[dict[str, str]] = {
    "minimum": "ge",
    "maximum": "le",
    "minLength": "min_length",
    "maxLength": "max_length",
    "minItems": "min_length",
    "maxItems": "max_length",
}

_BASIC_TYPES: Final[dict[str, Any]] = {
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "bytes": bytes,
    "dict[str, Any]": dict[str, Any],
    "datetime.datetime": datetime.datetime,
    "datetime.date": datetime.date,
    "datetime.time": datetime.time,
    "datetime.timedelta": datetime.timedelta,
    "uuid.UUID": UUID,
    "decimal.Decimal": Decimal,
}


@st.composite
def _inline_constraints(draw: st.DrawFn, json_type: str) -> dict[str, Any]:
    """Констрейнты, допустимые для типа: пары min<=max и pattern у строк."""
    schema: dict[str, Any] = {}
    families: tuple[tuple[str, str, int, int], ...] = {
        "string": (("minLength", "maxLength", 0, 24),),
        "integer": (("minimum", "maximum", -100, 100),),
        "number": (("minimum", "maximum", -100, 100),),
        "array": (("minItems", "maxItems", 0, 10),),
    }.get(json_type, ())
    for low_key, high_key, low, high in families:
        first = draw(st.integers(min_value=low, max_value=high))
        second = draw(st.integers(min_value=low, max_value=high))
        choice = draw(st.sampled_from(("skip", "low", "high", "pair")))
        if choice == "low":
            schema[low_key] = first
        elif choice == "high":
            schema[high_key] = second
        elif choice == "pair":
            schema[low_key] = min(first, second)
            schema[high_key] = max(first, second)
    if json_type == "string" and draw(st.booleans()):
        schema["pattern"] = draw(st.sampled_from(_PATTERN_POOL))
    return schema


@st.composite
def _enum_values(draw: st.DrawFn) -> list[str | int]:
    """Однородно-литеральный пул значений enum (без bool и float)."""
    return draw(
        st.lists(
            st.one_of(
                st.sampled_from(("red", "green", "blue")),
                st.integers(min_value=-9, max_value=9),
            ),
            min_size=1,
            max_size=4,
            unique=True,
        )
    )


@st.composite
def _type_list(draw: st.DrawFn) -> list[str]:
    """Type-список без неоднозначной пары int|float (null опционален)."""
    world = draw(st.sampled_from(("integer", "number", "none")))
    pool = ["string", "boolean"]
    if world != "none":
        pool.append(world)
    members = draw(
        st.lists(
            st.sampled_from(pool),
            min_size=1,
            max_size=len(pool),
            unique=True,
        )
    )
    if draw(st.booleans()):
        members.append("null")
    return members


@st.composite
def _union_variant(
    draw: st.DrawFn,
    json_types: tuple[str, ...],
) -> dict[str, Any]:
    """Ветка anyOf/oneOf: примитив с констрейнтами или null."""
    json_type = draw(st.sampled_from(json_types))
    if json_type == "null":
        return {"type": "null"}
    variant: dict[str, Any] = {"type": json_type}
    variant |= draw(_inline_constraints(json_type))
    return variant


@st.composite
def _supported_schemas(
    draw: st.DrawFn,
    depth: int = 1,
    *,
    allow_refs: bool = True,
) -> dict[str, Any]:
    """Схема из поддерживаемого universal.pymap подмножества JSON Schema.

    ``depth=0`` - только плоские схемы (примитив/enum/$ref); при
    ``allow_refs=False`` ссылки исключены (для проверок компиляции).
    """
    flat = ["primitive", "enum"]
    if allow_refs:
        flat.append("ref")
    kinds = flat if depth <= 0 else [*flat, "array", "type_list", "union"]
    kind = draw(st.sampled_from(kinds))
    if kind == "primitive":
        json_type = draw(st.sampled_from(_JSON_TYPES))
        schema: dict[str, Any] = {"type": json_type}
        constrained = draw(st.booleans())
        if constrained and json_type in ("string", "integer", "number"):
            schema |= draw(_inline_constraints(json_type))
        if json_type in _FORMATS and draw(st.booleans()):
            schema["format"] = draw(st.sampled_from(_FORMATS[json_type]))
        return schema
    if kind == "enum":
        return {"enum": draw(_enum_values())}
    if kind == "ref":
        name = draw(st.sampled_from(sorted(_REF_TARGETS)))
        return {"$ref": f"#/components/schemas/{name}"}
    if kind == "array":
        items = draw(_supported_schemas(depth - 1, allow_refs=allow_refs))
        return {
            "type": "array",
            "items": items,
            **draw(_inline_constraints("array")),
        }
    if kind == "type_list":
        return {"type": draw(_type_list())}
    world = draw(st.sampled_from(("integer", "number", "none")))
    json_types: tuple[str, ...] = ("string", "boolean", "null") + (
        (world,) if world != "none" else ()
    )
    variants = draw(
        st.lists(_union_variant(json_types), min_size=1, max_size=4),
    )
    return {draw(st.sampled_from(("anyOf", "oneOf"))): variants}


@st.composite
def _constraint_schema(draw: st.DrawFn) -> dict[str, Any]:
    """Плоская схема констрейнтов одной однородной группы (для meta_kwargs).

    msgspec.Meta запрещает смешивать числовые (ge/le) и строковые
    (min_length/max_length/pattern) констрейнты, поэтому группа одна -
    как у реальных схем, где констрейнты соответствуют типу узла.
    """
    group = draw(st.sampled_from(("numeric", "length", "items")))
    families: tuple[tuple[str, str, int, int], ...] = {
        "numeric": (("minimum", "maximum", -100, 100),),
        "length": (("minLength", "maxLength", 0, 24),),
        "items": (("minItems", "maxItems", 0, 10),),
    }[group]
    schema: dict[str, Any] = {}
    for low_key, high_key, low, high in families:
        first = draw(st.integers(min_value=low, max_value=high))
        second = draw(st.integers(min_value=low, max_value=high))
        choice = draw(st.sampled_from(("skip", "low", "high", "pair")))
        if choice == "low":
            schema[low_key] = first
        elif choice == "high":
            schema[high_key] = second
        elif choice == "pair":
            schema[low_key] = min(first, second)
            schema[high_key] = max(first, second)
    if group == "length" and draw(st.booleans()):
        schema["pattern"] = draw(st.sampled_from(_PATTERN_POOL))
    return schema


def _spec_for(schema: dict[str, Any]) -> dict[str, Any]:
    """Минимальная спека с таргетами всех $ref схемы (для resolve_ref)."""
    found: list[str] = []
    stack: list[Any] = [schema]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if "$ref" in node:
                found.append(str(node["$ref"]).rsplit("/", 1)[-1])
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return {
        "components": {
            "schemas": {name: _REF_TARGETS[name] for name in found},
        },
    }


def _split_top_level(expr: str, sep: str) -> list[str]:
    """Разрезает expr по sep на нулевой глубине скобок и кавычек."""
    parts: list[str] = []
    depth = 0
    quote: str | None = None
    start = 0
    pos = 0
    while pos < len(expr):
        char = expr[pos]
        if quote is not None:
            quote = None if char == quote else quote
        elif char in "'\"":
            quote = char
        elif char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif depth == 0 and expr.startswith(sep, pos):
            parts.append(expr[start:pos])
            start = pos + len(sep)
            pos += len(sep)
            continue
        pos += 1
    parts.append(expr[start:])
    return parts


def _meta_from_expr(expr: str) -> msgspec.Meta:
    """msgspec.Meta из текста ``msgspec.Meta(k=v, ...)`` (литералы)."""
    expr = expr.strip()
    prefix = "msgspec.Meta("
    assert expr.startswith(prefix) and expr.endswith(")")
    kwargs: dict[str, Any] = {}
    start = len(prefix)
    for piece in _split_top_level(expr[start:-1], ","):
        key, _, raw_value = piece.partition("=")
        kwargs[key.strip()] = ast.literal_eval(raw_value.strip())
    return msgspec.Meta(**kwargs)


def _runtime_expr(expr: str) -> Any:
    """Собирает typing-объект из строки модуля pymap без eval.

    Грамматика - ровно та, что эмитит генератор на поддерживаемом
    подмножестве: примитивы, Literal, list[...], Annotated[...], union'ы.
    """
    if expr == "None":
        return None
    if expr in _BASIC_TYPES:
        return _BASIC_TYPES[expr]
    if expr.startswith("list[") and expr.endswith("]"):
        list_alias: Any = list
        start = len("list[")
        return list_alias[_runtime_expr(expr[start:-1])]
    if expr.startswith("Literal[") and expr.endswith("]"):
        literal_alias: Any = Literal
        start = len("Literal[")
        values = ast.literal_eval("(" + expr[start:-1] + ",)")
        return literal_alias[values]
    members = _split_top_level(expr, " | ")
    if len(members) > 1:
        union: Any = _runtime_expr(members[0])
        for member in members[1:]:
            union = union | _runtime_expr(member)
        return union
    if expr.startswith("Annotated[") and expr.endswith("]"):
        start = len("Annotated[")
        pieces = _split_top_level(expr[start:-1], ",")
        annotated_alias: Any = Annotated
        return annotated_alias[
            _runtime_expr(pieces[0]),
            _meta_from_expr(pieces[1]),
        ]
    msg = (
        f"выражение вне грамматики contract_codegen.universal.pymap: {expr!r}"
    )
    raise AssertionError(msg)


@PROPERTY
@given(schema=_supported_schemas())
def test_py_type_and_meta_are_deterministic(schema: dict[str, Any]) -> None:
    """Одинаковая схема - идентичный вывод py_type/annotated_type/Meta."""
    spec = _spec_for(schema)
    assert py_type(spec, schema, where="s") == py_type(spec, schema, where="s")

    first_constants: NumericConstants = {}
    second_constants: NumericConstants = {}
    first_parts = meta_kwargs(schema, where="s", constants=first_constants)
    second_parts = meta_kwargs(schema, where="s", constants=second_constants)
    assert first_parts == second_parts
    assert first_constants == second_constants

    assert annotated_type(spec, schema, where="s") == annotated_type(
        spec,
        schema,
        where="s",
    )


@PROPERTY
@given(schema=_constraint_schema())
def test_meta_kwargs_round_trip(schema: dict[str, Any]) -> None:
    """Каждый поданный констрейнт попадает в Meta ровно один-в-один."""
    parts = meta_kwargs(schema, where="s")
    assert len(parts) == len(schema)
    pairs: list[tuple[str, object]] = []
    for part in parts:
        key, _, raw_value = part.partition("=")
        assert key in set(_META_ARGS.values()) | {"pattern"}
        pairs.append((key, ast.literal_eval(raw_value)))
    for json_key, arg in _META_ARGS.items():
        if json_key in schema:
            assert (arg, schema[json_key]) in pairs
    if "pattern" in schema:
        assert ("pattern", schema["pattern"]) in pairs


@PROPERTY
@given(schema=_constraint_schema())
def test_meta_kwargs_constants_mode(schema: dict[str, Any]) -> None:
    """Числа выносятся в Final-константы с сохранением значений."""
    constants: NumericConstants = {}
    parts = meta_kwargs(schema, where="s", constants=constants)
    keyed: list[tuple[str, str]] = []
    for part in parts:
        key, _, raw_value = part.partition("=")
        keyed.append((key, raw_value))
    for json_key, arg in _META_ARGS.items():
        if json_key not in schema:
            continue
        names = [name for key, name in keyed if key == arg]
        assert names
        assert any(
            name.isidentifier() and constants.get(name) == schema[json_key]
            for name in names
        )
    if "pattern" in schema:
        pattern_names = [name for key, name in keyed if key == "pattern"]
        assert any(
            ast.literal_eval(name) == schema["pattern"]
            for name in pattern_names
        )


@PROPERTY
@given(schema=_constraint_schema())
def test_meta_kwargs_builds_valid_msgspec_meta(schema: dict[str, Any]) -> None:
    """Собранные kwargs конструируют msgspec.Meta и Annotated без ошибок."""
    kwargs: dict[str, Any] = {}
    for part in meta_kwargs(schema, where="s"):
        key, _, raw_value = part.partition("=")
        kwargs[key] = ast.literal_eval(raw_value)
    meta = msgspec.Meta(**kwargs)
    annotated_alias: Any = Annotated
    wrapped = annotated_alias[str, meta]
    assert meta in wrapped.__metadata__


@PROPERTY
@given(schema=_supported_schemas(depth=1, allow_refs=False))
def test_generated_expressions_compile_as_runtime_objects(
    schema: dict[str, Any],
) -> None:
    """Строки py_type/annotated_type собираются в typing-объекты без eval."""
    raw = py_type({}, schema, where="s")
    assert _runtime_expr(raw) is not None or raw == "None"
    annotated_str = annotated_type({}, schema, where="s")
    assert _runtime_expr(annotated_str) is not None or annotated_str == "None"

    parts = meta_kwargs(schema, where="s")
    if not parts:
        assert annotated_str == raw
    elif " | " not in raw:
        assert annotated_str.startswith("Annotated[")
    elif raw.endswith(" | None") and raw.count(" | ") == 1:
        assert annotated_str.startswith("Annotated[")
        assert annotated_str.endswith(" | None")
    else:
        assert annotated_str == raw


@st.composite
def _wrapped_schema(draw: st.DrawFn) -> dict[str, Any]:
    """Поддерживаемая схема в случайной обёртке (или без неё)."""
    schema = draw(_supported_schemas(depth=1))
    wrapper = draw(st.sampled_from(_WRAPPER_KINDS))
    if wrapper == "property":
        return {"type": "object", "properties": {"field": schema}}
    if wrapper == "items":
        return {"type": "array", "items": schema}
    if wrapper == "additional":
        return {"type": "object", "additionalProperties": schema}
    if wrapper == "variant":
        return {"anyOf": [schema, {"type": "null"}]}
    return schema


@PROPERTY
@given(schema=_wrapped_schema())
def test_assert_supported_accepts_supported_subset(
    schema: dict[str, Any],
) -> None:
    """Поддерживаемое подмножество проходит assert_supported."""
    assert_supported(schema, "s")


@st.composite
def _poisoned_schema(draw: st.DrawFn) -> tuple[dict[str, Any], str]:
    """Поддерживаемая схема с "ядом" (allOf/not/patternProperties) внутри."""
    bad_key = draw(st.sampled_from(("allOf", "not", "patternProperties")))
    poison: dict[str, Any] = {bad_key: []}
    location = draw(st.sampled_from(_WRAPPER_KINDS))
    if location == "property":
        nested: dict[str, Any] = {
            "type": "object",
            "properties": {"inner": poison},
        }
        return {"type": "object", "properties": {"outer": nested}}, bad_key
    if location == "items":
        return {"type": "array", "items": poison}, bad_key
    if location == "additional":
        return {"type": "object", "additionalProperties": poison}, bad_key
    if location == "variant":
        return {"anyOf": [{"type": "string"}, poison]}, bad_key
    return poison, bad_key


@PROPERTY
@given(data=_poisoned_schema())
def test_assert_supported_rejects_unsupported_at_any_depth(
    data: tuple[dict[str, Any], str],
) -> None:
    """allOf/not/patternProperties на любой глубине - громкий ValueError."""
    schema, bad_key = data
    with pytest.raises(ValueError, match=bad_key):
        assert_supported(schema, "s")


@PROPERTY
@given(pattern=st.text(max_size=24))
def test_valid_pattern_returns_compilable_or_raises(pattern: str) -> None:
    """Результат valid_pattern всегда компилируется re, либо ValueError."""
    try:
        result = valid_pattern(pattern, "where")
    except ValueError:
        return
    re.compile(result)  # вне try: re.error здесь - падение теста
