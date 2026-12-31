"""Property-based тесты эмиттеров схем и структур (hypothesis).

``_dependency_order``: случайные $ref-графы - без циклов каждая схема
выходит строго после своих зависимостей (и gen_schemas раскладывает
class-декларации в том же порядке), с циклом - громкий ValueError,
никогда бесконечный цикл. ``gen_field``/``query_struct_fields``:
Unset-обработка (``| msgspec.UnsetType = msgspec.UNSET`` без Meta,
optional-output через ``| None = None``, force-list для массивов) и
round-trip default'ов через Final-константы.
"""

from typing import Any, Final, TypeAlias

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from contract_codegen.universal.emit_schemas import (
    _dependency_order,
    gen_schemas,
)
from contract_codegen.universal.pymap import (
    NumericConstants,
    annotated_type,
    py_type,
)
from contract_codegen.universal.structs import (
    default_expr,
    format_constants,
    gen_field,
    query_struct_fields,
)

MAX_EXAMPLES: Final = 50
PROPERTY: Final = settings(max_examples=MAX_EXAMPLES, deadline=None)

PROP_POOL: Final = ("alpha", "beta", "gamma")
FIELD_NAMES: Final = ("alpha", "beta2")
_FIELD_TYPES: Final = ("string", "integer", "number", "boolean")

_GraphCase: TypeAlias = tuple[
    dict[str, Any],
    list[str],
    dict[str, set[str]],
    frozenset[str],
]


@st.composite
def _field_schema(draw: st.DrawFn) -> dict[str, Any]:
    """Схема поля: примитив с констрейнтами, массив или union с null."""
    kind = draw(st.sampled_from(("primitive", "array", "union")))
    if kind == "primitive":
        json_type = draw(st.sampled_from(_FIELD_TYPES))
        schema: dict[str, Any] = {"type": json_type}
        if json_type == "string" and draw(st.booleans()):
            schema["minLength"] = draw(st.integers(0, 20))
        elif json_type in ("integer", "number") and draw(st.booleans()):
            schema["minimum"] = draw(st.integers(-100, 100))
        return schema
    if kind == "array":
        schema = {"type": "array", "items": {"type": "integer"}}
        if draw(st.booleans()):
            schema["minItems"] = draw(st.integers(0, 10))
        return schema
    members = ["string", "integer"]
    if draw(st.booleans()):
        members.append("null")
    return {"type": members}


@st.composite
def _ref_schema(draw: st.DrawFn, target: str) -> dict[str, Any]:
    """$ref на target в случайной форме: прямая, массив, optional-union."""
    ref = f"#/components/schemas/{target}"
    shape = draw(st.sampled_from(("plain", "array", "optional")))
    if shape == "array":
        return {"type": "array", "items": {"$ref": ref}}
    if shape == "optional":
        return {"anyOf": [{"$ref": ref}, {"type": "null"}]}
    return {"$ref": ref}


@st.composite
def _ref_components(draw: st.DrawFn, *, cyclic: bool) -> _GraphCase:
    """Компоненты со случайным $ref-графом.

    ``cyclic=False`` - строгий DAG (ссылки только на меньшие индексы);
    ``cyclic=True`` - дополнительно гарантированный цикл по префиксу имён.
    Возвращает (компоненты, перемешанный порядок, зависимости, skip).
    """
    size = draw(st.integers(min_value=1, max_value=7))
    names = [f"Sch{idx}" for idx in range(size)]
    components: dict[str, Any] = {}
    deps: dict[str, set[str]] = {}
    for idx, name in enumerate(names):
        allowed = names[:idx]
        targets = (
            set(
                draw(
                    st.lists(
                        st.sampled_from(allowed),
                        max_size=3,
                        unique=True,
                    ),
                ),
            )
            if allowed
            else set()
        )
        props: dict[str, Any] = {
            prop: {"type": "string"}
            for prop in draw(st.sets(st.sampled_from(PROP_POOL), max_size=2))
        }
        for target in sorted(targets):
            props[f"ref_{target}"] = draw(_ref_schema(target))
        deps[name] = set(targets)
        components[name] = {"type": "object", "properties": props}
    if cyclic:
        cycle_len = draw(st.integers(min_value=1, max_value=size))
        ring = names[:cycle_len]
        for idx, name in enumerate(ring):
            target = ring[(idx + 1) % cycle_len]
            components[name]["properties"][f"ring_{target}"] = draw(
                _ref_schema(target),
            )
            deps[name].add(target)
    referenced: set[str] = set()
    for targets in deps.values():
        referenced |= targets
    skippable = [name for name in names if name not in referenced]
    skip = (
        frozenset(
            draw(st.sets(st.sampled_from(skippable), max_size=len(skippable))),
        )
        if skippable
        else frozenset()
    )
    return components, draw(st.permutations(names)), deps, skip


@st.composite
def _query_scenario(draw: st.DrawFn) -> tuple[str, dict[str, Any]]:
    """(имя, схема) query-параметра: plain, с default или массив."""
    name = draw(st.sampled_from(FIELD_NAMES))
    kind = draw(st.sampled_from(("plain", "default", "array")))
    if kind == "plain":
        return name, {"type": "integer"}
    if kind == "default":
        json_type = draw(st.sampled_from(("integer", "string")))
        value = (
            draw(st.integers(min_value=-50, max_value=50))
            if json_type == "integer"
            else draw(st.sampled_from(("asc", "desc")))
        )
        schema: dict[str, Any] = {"type": json_type, "default": value}
        if json_type == "string" and draw(st.booleans()):
            schema["minLength"] = 1
        return name, schema
    return name, {"type": "array", "items": {"type": "integer"}}


@PROPERTY
@given(data=_ref_components(cyclic=False))
def test_dependency_order_emits_after_dependencies(data: _GraphCase) -> None:
    """Топо-порядок: каждая схема после всех своих $ref-зависимостей."""
    components, order, deps, _ = data
    ordered = _dependency_order(components, order)
    assert sorted(ordered) == sorted(order)
    position = {name: idx for idx, name in enumerate(ordered)}
    for name, targets in deps.items():
        for target in targets:
            assert position[target] < position[name]


@PROPERTY
@given(data=_ref_components(cyclic=True))
def test_dependency_order_detects_cycles(data: _GraphCase) -> None:
    """Циклы по $ref - ValueError, а не бесконечный цикл."""
    components, order, _, _ = data
    with pytest.raises(ValueError, match="Циклические"):
        _dependency_order(components, order)


@PROPERTY
@given(data=_ref_components(cyclic=False))
def test_gen_schemas_emits_classes_in_dependency_order(
    data: _GraphCase,
) -> None:
    """gen_schemas: class-декларации в топо-порядке зависимостей."""
    components, _, deps, skip = data
    source = gen_schemas(
        {"components": {"schemas": components}},
        skip_schemas=skip,
        file_header="",
    )
    emitted = [name for name in components if name not in skip]
    for name in emitted:
        assert f"class {name}(" in source
    for name in skip:
        assert f"class {name}(" not in source
    position = {name: source.index(f"class {name}(") for name in emitted}
    for name, targets in deps.items():
        if name in skip:
            continue
        for target in targets & set(emitted):
            assert position[target] < position[name]
    compile(source, "<schemas>", "exec")  # синтаксис модуля валиден


@PROPERTY
@given(schema=_field_schema(), name=st.sampled_from(FIELD_NAMES))
def test_gen_field_unset_shapes(schema: dict[str, Any], name: str) -> None:
    """Формы gen_field для required / Unset-input / optional-output."""
    raw = py_type({}, schema, where="w")
    annotated = annotated_type({}, schema, where="w")

    required = gen_field(
        {},
        name,
        schema,
        required=True,
        is_input=False,
        owner="S",
    )
    assert required == f"{name}: {annotated}"

    unset = gen_field(
        {},
        name,
        schema,
        required=False,
        is_input=True,
        owner="S",
    )
    assert unset == f"{name}: {raw} | msgspec.UnsetType = msgspec.UNSET"
    assert "msgspec.Meta(" not in unset  # констрейнты на Unset-union запрещены

    optional = gen_field(
        {},
        name,
        schema,
        required=False,
        is_input=False,
        owner="S",
    )
    if annotated.endswith(" | None") or annotated == "None":
        # nullable: null валиден по спеке - поле кодируется настоящим null
        assert optional == f"{name}: {annotated} = None"
    else:
        # не-nullable optional: UNSET - msgspec пропускает поле при encode
        # (None дал бы "field": null, которого нет в спеке); Meta на
        # union с UnsetType запрещён
        assert optional == f"{name}: {raw} | msgspec.UnsetType = msgspec.UNSET"
        assert "msgspec.Meta(" not in optional


@PROPERTY
@given(data=_query_scenario())
def test_query_struct_fields_shapes(data: tuple[str, dict[str, Any]]) -> None:
    """Query-поля: массив -> force-list, default -> Annotated, иначе Unset."""
    name, schema = data
    fields, force_list = query_struct_fields(
        {},
        [{"name": name, "schema": schema}],
        owner="q",
    )
    assert len(fields) == 1
    if schema.get("type") == "array":
        plain = py_type({}, schema, where=f"q_{name}")
        assert fields[0] == f"{name}: {plain} = []"
        assert force_list == frozenset({name})
    elif "default" in schema:
        expected = (
            f"{name}: {annotated_type({}, schema, where=f'q_{name}')}"
            f" = {default_expr('q', name, schema['default'], None)}"
        )
        assert fields[0] == expected
        assert force_list == frozenset()
    else:
        plain = py_type({}, schema, where=f"q_{name}")
        assert fields[0] == (
            f"{name}: {plain} | msgspec.UnsetType = msgspec.UNSET"
        )
        assert force_list == frozenset()


@PROPERTY
@given(
    owner=st.sampled_from(("S", "Wrap1", "x_y")),
    field_name=st.sampled_from(("f", "g2")),
    value=st.one_of(
        st.integers(min_value=-10000, max_value=10000),
        st.floats(width=16, allow_nan=False, allow_infinity=False),
        st.booleans(),
        st.text(max_size=40),
    ),
)
def test_default_expr_and_format_constants(
    owner: str,
    field_name: str,
    value: Any,
) -> None:
    """default_expr: числа - имена Final-констант, остальное - repr."""
    assert default_expr(owner, field_name, value, None) == repr(value)

    constants: NumericConstants = {}
    expr = default_expr(owner, field_name, value, constants)
    if isinstance(value, bool) or not isinstance(value, int | float):
        assert expr == repr(value)
        assert not constants
    else:
        raw = f"_DEFAULT_{owner}_{field_name}".upper()
        const_name = "".join(
            ch if ch.isalnum() or ch == "_" else "_" for ch in raw
        )
        assert expr == const_name
        assert constants == {const_name: value}
        block = format_constants(constants)
        assert f"{const_name}: Final = " in block
    assert format_constants({}) == ""
