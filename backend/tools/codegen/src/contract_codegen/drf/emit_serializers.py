"""Эмиттер serializers/: DRF-сериализаторы схем и query-параметров.

Схемы контракта раскладываются по модулям по префиксам имени
(RenderConfig.serializer_modules, самое длинное совпадение побеждает),
чтобы импорты между модулями оставались ациклическими. Правила полей:

- тело: CharField/IntegerField/BooleanField с констрейнтами спеки,
  ChoiceField для enum, RegexField для pattern, ListField для массивов
  (allow_empty=False при minItems), вложенные схемы - вложенные
  сериализаторы; format из спеки намеренно не переносится: его не
  проверял и msgspec (email-формат по-прежнему проверяет сервис);
- строки без minLength получают allow_blank=True: пустая строка раньше
  проходила разбор msgspec, поведение сохраняется;
- query: значения приходят строками запроса, enum из целых переводится
  в IntegerField с min_value/max_value (диапазон равен набору значений),
  массивные параметры собираются через _list_fields (force-list);
- вывод: поля без констрейнтов (валидация - работа входа и сервиса),
  nullable - allow_null=True, значения msgspec.UNSET пропускает базовый
  OutStructSerializer;
- конверт пагинации (skip-схемы Paginated*) разворачивается в пару
  Page{Item}Serializer / Paginated{Item}Serializer в модуле common;
- числовые констрейнты полей пишутся инлайн, константы модуля - только
  для наборов enum и длинных pattern (лимит строки 79); строки
  аргументов to_struct пишутся в одну строку: перенос делает ruff
  format (тот же конвейер, что у остальных артефактов).
"""

import textwrap
from collections.abc import Mapping
from typing import Any, NamedTuple

from contract_codegen.universal.emit_schemas import refs_of
from contract_codegen.universal.naming import pascal_camel
from contract_codegen.universal.pymap import (
    NumericConstants,
    pattern_expr,
)
from contract_codegen.universal.render import RenderConfig
from contract_codegen.universal.spec import resolve_ref
from contract_codegen.universal.structs import format_constants

_DEFAULT_MODULE = "users"
_COMMON_MODULE = "common"
_SUMMARY_LIMIT = 69


class _ClassArtifact(NamedTuple):
    """Класс сериализатора и наборы имён для блока импортов."""

    text: str
    structs: frozenset[str]
    serializers: frozenset[str]


def serializer_module_map(
    spec: dict[str, Any],
    skip_schemas: frozenset[str],
    render: RenderConfig,
) -> dict[str, str]:
    """{имя схемы -> модуль serializers/}; конверт пагинации - common."""
    mapping: dict[str, str] = {}
    for name in spec["components"]["schemas"]:
        if name in skip_schemas:
            if name.startswith("Paginated"):
                mapping[name] = _COMMON_MODULE
            continue
        mapping[name] = _assign(name, render.serializer_modules)
    return mapping


def _assign(name: str, mapping: Mapping[str, str]) -> str:
    """Модуль схемы: самое длинное совпадение префикса; иначе дефолт."""
    for prefix in sorted(mapping, key=len, reverse=True):
        if name.startswith(prefix):
            return mapping[prefix]
    return _DEFAULT_MODULE


def gen_serializers(
    spec: dict[str, Any],
    operations: list[dict[str, Any]],
    skip_schemas: frozenset[str],
    render: RenderConfig,
    module_map: dict[str, str],
) -> dict[str, str]:
    """Все файлы serializers/: схемы, query-параметры, конверт пагинации."""
    components: dict[str, Any] = spec["components"]["schemas"]
    by_module: dict[str, list[str]] = {}
    for name, module in module_map.items():
        if name not in skip_schemas or name.startswith("Paginated"):
            by_module.setdefault(module, []).append(name)
    files: dict[str, str] = {}
    for module, names in sorted(by_module.items()):
        files[f"serializers/{module}.py"] = _module_file(
            spec,
            render,
            module_map,
            module=module,
            names=sorted(names),
            components=components,
        )
    if any(op["query_params"] for op in operations):
        files["serializers/queries.py"] = _queries_file(
            spec,
            render,
            operations,
        )
    return files


def _module_file(
    spec: dict[str, Any],
    render: RenderConfig,
    module_map: dict[str, str],
    *,
    module: str,
    names: list[str],
    components: dict[str, Any],
) -> str:
    """Один модуль serializers/<module>.py: импорты, константы, классы."""
    constants: NumericConstants = {}
    choices: dict[str, tuple[object, ...]] = {}
    artifacts: list[_ClassArtifact] = []
    defined = {f"{name}Serializer" for name in names}
    for name in _module_order(components, names):
        if module == _COMMON_MODULE and name.startswith("Paginated"):
            artifacts.extend(
                _envelope_classes(
                    spec,
                    module_map,
                    components=components,
                    name=name,
                )
            )
            continue
        artifacts.append(
            _serializer_class(
                spec,
                module_map,
                module=module,
                name=name,
                schema=components[name],
                constants=constants,
                choices=choices,
            )
        )
    return (
        render.file_header
        + _module_imports(
            render,
            module_map,
            module=module,
            artifacts=artifacts,
            has_constants=bool(constants) or bool(choices),
            defined=defined,
        )
        + "\n"
        + format_constants(constants)
        + _choices_block(choices)
        + "\n\n".join(artifact.text for artifact in artifacts)
    )


def _module_order(
    components: dict[str, Any],
    names: list[str],
) -> list[str]:
    """Топо-порядок схем модуля; $ref вне модуля считаются импортом.

    Классы сериализаторов вычисляют поля при создании, поэтому
    вложенные ссылки должны быть определены раньше использующего
    класса. Ссылки на чужие модули - импорты в шапке, они не мешают.
    """
    local = set(names)
    remaining = dict.fromkeys(names)
    emitted: set[str] = set()
    ordered: list[str] = []
    while remaining:
        ready = [
            name
            for name in remaining
            if (refs_of(components[name]) & local) <= emitted
        ]
        if not ready:
            msg = f"Циклические $ref между схемами: {sorted(remaining)}"
            raise ValueError(msg)
        ordered.extend(ready)
        emitted.update(ready)
        for name in ready:
            del remaining[name]
    return ordered


def _envelope_classes(
    spec: dict[str, Any],
    module_map: dict[str, str],
    *,
    components: dict[str, Any],
    name: str,
) -> list[_ClassArtifact]:
    """Пара Page{Item}/Paginated{Item} из схемы конверта пагинации."""
    schema = resolve_ref(spec, components[name])
    try:
        item_ref = schema["properties"]["page"]["properties"]["object_list"][
            "items"
        ]["$ref"]
    except (KeyError, TypeError) as exc:
        msg = f"{name}: конверт пагинации ожидается как page.object_list"
        raise ValueError(msg) from exc
    item = str(item_ref).split("/")[-1]
    page = (
        f"@final\nclass Page{item}Serializer(OutStructSerializer):\n"
        f'    """Страница конверта пагинации для {item}."""\n\n'
        "    number = serializers.IntegerField()\n"
        f"    object_list = {item}Serializer(many=True)\n"
    )
    envelope = (
        f"@final\nclass Paginated{item}Serializer(OutStructSerializer):\n"
        f'    """Конверт пагинации контракта для {item}."""\n\n'
        "    count = serializers.IntegerField()\n"
        "    num_pages = serializers.IntegerField()\n"
        "    per_page = serializers.IntegerField()\n"
        f"    page = Page{item}Serializer()\n"
    )
    del module_map
    return [
        _ClassArtifact(page, frozenset(), frozenset({f"{item}Serializer"})),
        _ClassArtifact(
            envelope,
            frozenset(),
            frozenset({f"{item}Serializer", f"Page{item}Serializer"}),
        ),
    ]


def _module_imports(
    render: RenderConfig,
    module_map: dict[str, str],
    *,
    module: str,
    artifacts: list[_ClassArtifact],
    has_constants: bool,
    defined: set[str],
) -> str:
    """Блок импортов модуля по факту использования в классах."""
    body = "\n\n".join(artifact.text for artifact in artifacts)
    lines: list[str] = []
    typing_names: list[str] = []
    if has_constants:
        typing_names.append("Final")
    if "@final" in body:
        typing_names.append("final")
    if typing_names:
        lines.append(f"from typing import {', '.join(sorted(typing_names))}")
    if "msgspec.UNSET" in body:
        lines.append("")
        lines.append("import msgspec")
    if "serializers." in body:
        lines.append("from rest_framework import serializers")
    bases = sorted(
        base
        for base in (
            "OutStructSerializer",
            "QuerySerializer",
            "StrictSerializer",
        )
        if base in body
    )
    if bases:
        lines.append(f"from {render.serialization_module} import (")
        lines.extend(f"    {base}," for base in bases)
        lines.append(")")
    struct_names = sorted(
        {name for artifact in artifacts for name in artifact.structs},
    )
    if struct_names:
        lines.append(f"from {render.schemas_module} import (")
        lines.extend(f"    {name}," for name in struct_names)
        lines.append(")")
    lines.extend(
        _foreign_imports(
            render,
            module_map,
            module=module,
            artifacts=artifacts,
            defined=defined,
        )
    )
    return "\n".join(lines) + "\n\n"


def _foreign_imports(
    render: RenderConfig,
    module_map: dict[str, str],
    *,
    module: str,
    artifacts: list[_ClassArtifact],
    defined: set[str],
) -> list[str]:
    """Импорты чужих сериализаторов (вложенные ссылки других модулей)."""
    foreign: dict[str, set[str]] = {}
    for artifact in artifacts:
        for serializer in artifact.serializers:
            if serializer in defined:
                continue
            if module == _COMMON_MODULE and serializer.startswith(
                ("Page", "Paginated"),
            ):
                # Классы конверта пагинации определяются в этом модуле.
                continue
            schema_name = serializer.removesuffix("Serializer")
            target = module_map.get(schema_name, _DEFAULT_MODULE)
            if target != module:
                foreign.setdefault(target, set()).add(serializer)
    lines: list[str] = []
    for target, names in sorted(foreign.items()):
        lines.append(
            f"from {render.generated_package}.serializers.{target} import (",
        )
        lines.extend(f"    {name}," for name in sorted(names))
        lines.append(")")
    return lines


def _scalar_list_expr(items: dict[str, Any], *, depth: int) -> str:
    """ListField для массива скаляров; вложенные массивы - рекурсией."""
    if depth <= 0:
        msg = "слишком глубокая вложенность массивов в выходной схеме"
        raise ValueError(msg)
    if items.get("type") == "array":
        child = _scalar_list_expr(
            items.get("items", {}),
            depth=depth - 1,
        )
    else:
        child = "serializers.Field()"
    return f"serializers.ListField(child={child})"


def _serializer_class(
    spec: dict[str, Any],
    module_map: dict[str, str],
    *,
    module: str,
    name: str,
    schema: dict[str, Any],
    constants: NumericConstants,
    choices: dict[str, tuple[object, ...]],
) -> _ClassArtifact:
    """Класс сериализатора одной схемы: поля и to_struct для входа."""
    is_input = name.endswith(("In", "Input"))
    base = "StrictSerializer" if is_input else "OutStructSerializer"
    required = set(schema.get("required", []))
    props: dict[str, Any] = schema.get("properties", {})
    structs: set[str] = set()
    foreign: set[str] = set()
    field_lines: list[str] = []
    for prop, prop_schema in props.items():
        line, line_structs, line_foreign = _field_line(
            spec,
            module_map,
            module=module,
            owner=name,
            prop=prop,
            schema=prop_schema,
            required=prop in required,
            is_input=is_input,
            constants=constants,
            choices=choices,
        )
        field_lines.append(line)
        structs |= line_structs
        foreign |= line_foreign
    fields_body = "\n".join(f"    {line}" for line in field_lines)
    head = (
        f"@final\nclass {name}Serializer({base}):\n"
        f"{_doc_block(schema, name)}\n{fields_body}\n"
    )
    if not is_input:
        return _ClassArtifact(head, frozenset(structs), frozenset(foreign))
    tail, tail_structs = _to_struct_method(
        spec,
        name=name,
        schema=schema,
    )
    return _ClassArtifact(
        head + tail,
        frozenset(structs | tail_structs),
        frozenset(foreign),
    )


def _doc_block(schema: dict[str, Any], name: str) -> str:
    """Docstring класса: описание схемы, склеенное в один абзац.

    Если описание целиком не влезает в строку, оно делится на первое
    предложение (summary, D415/D205) и остаток с переносом по ширине.
    """
    raw = schema.get("description")
    summary = ""
    if isinstance(raw, str) and raw.strip():
        summary = " ".join(
            line.strip() for line in raw.splitlines() if line.strip()
        )
    if not summary:
        summary = f"Схема {name} из контракта."
    if len(summary) <= _SUMMARY_LIMIT:
        return f'    """{summary}"""'
    boundary = summary.find(". ")
    if boundary < 0:
        msg = f"{name}: описание без границы предложения не укладывается"
        raise ValueError(msg)
    first = summary[: boundary + 1]
    if len(first) > _SUMMARY_LIMIT:
        msg = f"{name}: первое предложение описания слишком длинное"
        raise ValueError(msg)
    rest_from = boundary + 1
    rest = summary[rest_from:].strip()
    wrapped = textwrap.wrap(rest, width=_SUMMARY_LIMIT)
    body = "\n".join(f"    {line}" for line in wrapped)
    return f'    """{first}\n\n{body}\n    """'


def _field_line(
    spec: dict[str, Any],
    module_map: dict[str, str],
    *,
    module: str,
    owner: str,
    prop: str,
    schema: dict[str, Any],
    required: bool,
    is_input: bool,
    constants: NumericConstants,
    choices: dict[str, tuple[object, ...]],
) -> tuple[str, set[str], set[str]]:
    """Строка объявленного поля; попутно имена структур и чужих классов."""
    if isinstance(schema.get("$ref"), str):
        ref = str(schema["$ref"]).split("/")[-1]
        expr = f"{ref}Serializer()"
        if not required:
            expr = f"{ref}Serializer(required=False)"
        return f"{prop} = {expr}", set(), {f"{ref}Serializer"}
    resolved = resolve_ref(spec, schema)
    where = f"{owner}_{prop}"
    if is_input:
        if not required:
            expr, structs, foreign = _unconstrained_input_field(resolved)
        else:
            expr, structs, foreign = _input_field_expr(
                spec,
                module_map,
                module=module,
                owner=owner,
                prop=prop,
                schema=resolved,
                where=where,
                constants=constants,
                choices=choices,
            )
        return f"{prop} = {expr}", structs, foreign
    expr, structs, foreign = _output_field_expr(
        module=module,
        prop=prop,
        schema=resolved,
    )
    if not required:
        expr = _with_kwarg(expr, "required=False")
    return f"{prop} = {expr}", structs, foreign


def _with_kwarg(expr: str, kwarg: str) -> str:
    """Вставляет kwarg в начало выражения-конструктора поля."""
    head, sep, inner = expr.partition("(")
    if not sep:
        msg = f"поле без конструктора: {expr}"
        raise ValueError(msg)
    if not inner:
        return f"{head}({kwarg})"
    return f"{head}({kwarg}, {inner}"


def _input_field_expr(
    spec: dict[str, Any],
    module_map: dict[str, str],
    *,
    module: str,
    owner: str,
    prop: str,
    schema: dict[str, Any],
    where: str,
    constants: NumericConstants,
    choices: dict[str, tuple[object, ...]],
) -> tuple[str, set[str], set[str]]:
    """Выражение входного поля: констрейнты спеки как kwargs DRF.

    Необязательные поля тела (required=False) попадают в структуру со
    значением msgspec.UNSET: констрейнты на union с UnsetType msgspec
    не проверял (их проверяет сервис), поэтому и сериализатор их не
    ставит - иначе 400 получил бы другой loc. Развилка для
    необязательных полей - _unconstrained_input_field, её зовёт
    _field_line до вызова сюда.
    """
    required_part: list[str] = []
    if "enum" in schema:
        return (
            _choice_field(owner, prop, schema, required_part, choices),
            set(),
            set(),
        )
    json_type = schema.get("type")
    if json_type == "array":
        return _list_field_expr(
            spec,
            module_map,
            module=module,
            owner=owner,
            prop=prop,
            schema=schema,
            required=True,
            where=where,
            constants=constants,
            choices=choices,
        )
    if json_type == "integer":
        parts = [*required_part]
        if "minimum" in schema:
            parts.append(f"min_value={schema['minimum']}")
        if "maximum" in schema:
            parts.append(f"max_value={schema['maximum']}")
        return f"serializers.IntegerField({', '.join(parts)})", set(), set()
    if json_type == "boolean":
        expr = f"serializers.BooleanField({', '.join(required_part)})"
        return expr, set(), set()
    if json_type == "string":
        parts = [*required_part]
        if "minLength" not in schema:
            parts.append("allow_blank=True")
        parts.extend(_length_kwargs(schema))
        if "pattern" in schema:
            pattern = pattern_expr(str(schema["pattern"]), where, constants)
            parts.append(f"regex={pattern}")
            expr = f"serializers.RegexField({', '.join(parts)})"
            return expr, set(), set()
        expr = f"serializers.CharField({', '.join(parts)})"
        return expr, set(), set()
    msg = f"{where}: неподдерживаемый тип входного поля {json_type!r}"
    raise ValueError(msg)


def _unconstrained_input_field(
    schema: dict[str, Any],
) -> tuple[str, set[str], set[str]]:
    """Поле без констрейнтов: только тип (см. _input_field_expr)."""
    json_type = schema.get("type")
    if json_type == "array":
        items = schema.get("items", {})
        if isinstance(items.get("$ref"), str):
            ref = str(items["$ref"]).split("/")[-1]
            expr = (
                "serializers.ListField(required=False, "
                f"child={ref}Serializer())"
            )
            return expr, set(), {f"{ref}Serializer"}
        expr = (
            "serializers.ListField(required=False, "
            "child=serializers.CharField(allow_blank=True))"
        )
        return expr, set(), set()
    if json_type == "integer":
        return "serializers.IntegerField(required=False)", set(), set()
    if json_type == "boolean":
        return "serializers.BooleanField(required=False)", set(), set()
    if json_type == "string":
        expr = "serializers.CharField(required=False, allow_blank=True)"
        return expr, set(), set()
    msg = f"неподдерживаемый тип необязательного поля {json_type!r}"
    raise ValueError(msg)


def _list_field_expr(
    spec: dict[str, Any],
    module_map: dict[str, str],
    *,
    module: str,
    owner: str,
    prop: str,
    schema: dict[str, Any],
    required: bool,
    where: str,
    constants: NumericConstants,
    choices: dict[str, tuple[object, ...]],
) -> tuple[str, set[str], set[str]]:
    """ListField: ребёнок - вложенный сериализатор или скалярное поле."""
    required_part = [] if required else ["required=False"]
    items = schema.get("items", {})
    foreign: set[str] = set()
    if isinstance(items.get("$ref"), str):
        ref = str(items["$ref"]).split("/")[-1]
        child = f"{ref}Serializer()"
        foreign.add(f"{ref}Serializer")
    else:
        child, _, _ = _input_field_expr(
            spec,
            module_map,
            module=module,
            owner=owner,
            prop=f"{prop}_item",
            schema=resolve_ref(spec, items),
            where=f"{where}_item",
            constants=constants,
            choices=choices,
        )
    parts = [*required_part, f"child={child}"]
    if schema.get("minItems") == 1:
        parts.append("allow_empty=False")
    elif "minItems" in schema:
        parts.append(f"min_length={schema['minItems']}")
    if "maxItems" in schema:
        parts.append(f"max_length={schema['maxItems']}")
    expr = f"serializers.ListField({', '.join(parts)})"
    return expr, set(), foreign


def _choice_field(
    owner: str,
    prop: str,
    schema: dict[str, Any],
    required_part: list[str],
    choices: dict[str, tuple[object, ...]],
) -> str:
    """ChoiceField с модулем-константой набора значений enum."""
    const_name = f"_{owner}_{prop}_CHOICES".upper()
    choices.setdefault(const_name, tuple(schema["enum"]))
    parts = [*required_part, f"choices={const_name}"]
    return f"serializers.ChoiceField({', '.join(parts)})"


def _length_kwargs(schema: dict[str, Any]) -> list[str]:
    """min_length/max_length из minLength/maxLength спеки."""
    parts: list[str] = []
    if "minLength" in schema:
        parts.append(f"min_length={schema['minLength']}")
    if "maxLength" in schema:
        parts.append(f"max_length={schema['maxLength']}")
    return parts


def _output_field_expr(
    *,
    module: str,
    prop: str,
    schema: dict[str, Any],
) -> tuple[str, set[str], set[str]]:
    """Выражение выходного поля: тип без валидации, null по спеке."""
    if isinstance(schema.get("$ref"), str) or schema.get("type") == "array":
        return _output_nested_expr(module=module, prop=prop, schema=schema)
    if "anyOf" in schema or "oneOf" in schema:
        # Union без единого типа: поле-пропуск (DRF Field) отдает значение
        # как есть, констрейнты веток проверяет сервис.
        return "serializers.Field()", set(), set()
    json_type = schema.get("type")
    if isinstance(json_type, list):
        # Nullable-union контракта: сейчас это строки с null (avatar).
        return "serializers.CharField(allow_null=True)", set(), set()
    if json_type == "integer":
        return "serializers.IntegerField()", set(), set()
    if json_type == "boolean":
        return "serializers.BooleanField()", set(), set()
    if json_type == "string":
        return "serializers.CharField()", set(), set()
    msg = f"{module}.{prop}: неподдерживаемый тип выходного поля"
    raise ValueError(msg)


def _output_nested_expr(
    *,
    module: str,
    prop: str,
    schema: dict[str, Any],
) -> tuple[str, set[str], set[str]]:
    """Вложенный выход ($ref или массив): сериализатор или ListField."""
    if isinstance(schema.get("$ref"), str):
        ref = str(schema["$ref"]).split("/")[-1]
        return f"{ref}Serializer()", set(), {f"{ref}Serializer"}
    items = schema.get("items", {})
    if isinstance(items.get("$ref"), str):
        ref = str(items["$ref"]).split("/")[-1]
        expr = f"{ref}Serializer(many=True)"
        return expr, set(), {f"{ref}Serializer"}
    # Массив скаляров (в том числе вложенные массивы): ListField с
    # ребенком-пропуском - значения отдаются как есть.
    del module, prop
    return _scalar_list_expr(items, depth=4), set(), set()


def _to_struct_method(
    spec: dict[str, Any],
    *,
    name: str,
    schema: dict[str, Any],
) -> tuple[str, set[str]]:
    """Метод to_struct: validated_data -> контрактная структура."""
    required = set(schema.get("required", []))
    props: dict[str, Any] = schema.get("properties", {})
    structs: set[str] = {name}
    lines: list[str] = []
    for prop, prop_schema in props.items():
        line, used = _ctor_arg_line(
            spec,
            prop,
            schema=prop_schema,
            required=prop in required,
        )
        lines.append(line)
        structs |= used
    body = "\n".join(f"        {line}" for line in lines)
    method = (
        f"    def to_struct(self) -> {name}:\n"
        f'        """validated_data -> контрактная структура {name}."""\n'
        "        data = self.validated_data\n"
        f"        return {name}(\n{body}\n        )\n"
    )
    return method, structs


def _ctor_arg_line(
    spec: dict[str, Any],
    prop: str,
    *,
    schema: dict[str, Any],
    required: bool,
) -> tuple[str, set[str]]:
    """Один аргумент конструктора структуры в to_struct."""
    resolved = resolve_ref(spec, schema)
    if isinstance(schema.get("$ref"), str):
        ref = str(schema["$ref"]).split("/")[-1]
        return f'{prop}={ref}(**data["{prop}"]),', {ref}
    items = resolved.get("items", {})
    if resolved.get("type") == "array" and isinstance(
        items.get("$ref"),
        str,
    ):
        ref = str(items["$ref"]).split("/")[-1]
        if required:
            line = f'{prop}=[{ref}(**item) for item in data["{prop}"]],'
        else:
            line = (
                f'{prop}=[{ref}(**item) for item in data["{prop}"]] '
                f'if "{prop}" in data else msgspec.UNSET,'
            )
        return line, {ref}
    if required:
        return f'{prop}=data["{prop}"],', set()
    return f'{prop}=data.get("{prop}", msgspec.UNSET),', set()


def _choices_block(choices: dict[str, tuple[object, ...]]) -> str:
    """Блок констант-наборов enum: типизированные Final-кортежи."""
    if not choices:
        return ""
    lines: list[str] = []
    for name, values in sorted(choices.items()):
        elem = "int" if all(isinstance(v, int) for v in values) else "str"
        items = ", ".join(repr(v) for v in values)
        lines.append(f"{name}: Final[tuple[{elem}, ...]] = ({items},)")
    return "\n".join(lines) + "\n\n"


def _queries_file(
    spec: dict[str, Any],
    render: RenderConfig,
    operations: list[dict[str, Any]],
) -> str:
    """serializers/queries.py: по сериализатору на операцию с query."""
    constants: NumericConstants = {}
    blocks: list[str] = []
    query_structs: list[str] = []
    for op in operations:
        if not op["query_params"]:
            continue
        query_structs.append(f"{pascal_camel(str(op['op']))}Query")
        blocks.append(_query_serializer(spec, op, constants=constants))
    body = "\n\n".join(blocks)
    lines: list[str] = ["from typing import ClassVar, final"]
    if "msgspec.UNSET" in body:
        lines.append("")
        lines.append("import msgspec")
    lines.append("from rest_framework import serializers")
    lines.append("")
    lines.append(f"from {render.serialization_module} import QuerySerializer")
    lines.append(f"from {render.contracts_module} import (")
    lines.extend(f"    {name}," for name in sorted(query_structs))
    lines.append(")")
    const_block = format_constants(constants)
    return (
        render.file_header
        + "\n".join(lines)
        + "\n\n"
        + const_block
        + body
        + "\n"
    )


def _query_serializer(
    spec: dict[str, Any],
    op: dict[str, Any],
    *,
    constants: NumericConstants,
) -> str:
    """Класс QuerySerializer одной операции: поля и to_struct."""
    op_id = str(op["op"])
    struct_name = f"{pascal_camel(op_id)}Query"
    list_fields = sorted(
        str(param["name"])
        for param in op["query_params"]
        if resolve_ref(spec, param["schema"]).get("type") == "array"
    )
    field_lines = [
        _query_field_line(owner=op_id, param=param, constants=constants)
        for param in op["query_params"]
    ]
    fields_body = "\n".join(f"    {line}" for line in field_lines)
    extra = ""
    if list_fields:
        members = ", ".join(repr(name) for name in list_fields)
        extra = (
            "\n\n"
            "    _list_fields: ClassVar[frozenset[str]] = frozenset({"
            f"{members}}})"
        )
    ctor_lines: list[str] = []
    for param in op["query_params"]:
        name = str(param["name"])
        schema = resolve_ref(spec, param["schema"])
        if schema.get("type") == "array":
            ctor_lines.append(f'{name}=data.get("{name}", []),')
        elif "default" in schema:
            ctor_lines.append(
                f'{name}=data.get("{name}", {schema["default"]!r}),',
            )
        else:
            ctor_lines.append(
                f'{name}=data.get("{name}", msgspec.UNSET),',
            )
    ctor_body = "\n".join(f"        {line}" for line in ctor_lines)
    return (
        f"@final\nclass {struct_name}Serializer(QuerySerializer):\n"
        f'    """Query-параметры {op_id} из контракта."""{extra}\n\n'
        f"{fields_body}\n\n"
        f"    def to_struct(self) -> {struct_name}:\n"
        f'        """validated_data -> контрактная структура {struct_name}.'
        f'"""\n'
        "        data = self.validated_data\n"
        f"        return {struct_name}(\n{ctor_body}\n        )\n"
    )


def _query_int_kwargs(
    schema: dict[str, Any],
    unconstrained: bool,
) -> list[str]:
    """Аргументы kwargs целочисленного query-поля: enum как диапазон."""
    if "enum" in schema and not unconstrained:
        values = sorted(int(v) for v in schema["enum"])
        return [f"min_value={values[0]}", f"max_value={values[-1]}"]
    parts: list[str] = []
    if "minimum" in schema:
        parts.append(f"min_value={schema['minimum']}")
    if "maximum" in schema:
        parts.append(f"max_value={schema['maximum']}")
    return parts


def _query_field_line(
    *,
    owner: str,
    param: dict[str, Any],
    constants: NumericConstants,
) -> str:
    """Поле query-сериализатора: значение строки запроса -> DRF-поле.

    Параметры без default в спеке идут в структуру как msgspec.UNSET:
    констрейнты таких полей msgspec не проверял (их проверяет сервис),
    поэтому и сериализатор их не ставит.
    """
    name = str(param["name"])
    schema = resolve_ref({}, param["schema"])
    unconstrained = "default" not in schema and schema.get("type") != "array"
    if schema.get("type") == "array":
        # Элементы массива - строки без minLength в контракте: allow_blank
        # сохраняет поведение msgspec для пустых значений.
        return (
            f"{name} = serializers.ListField("
            "child=serializers.CharField(allow_blank=True), required=False)"
        )
    parts = ["required=False"]
    if schema.get("type") == "integer" or "enum" in schema:
        parts.extend(_query_int_kwargs(schema, unconstrained))
        return f"{name} = serializers.IntegerField({', '.join(parts)})"
    if unconstrained:
        expr = "serializers.CharField(required=False, allow_blank=True)"
        return f"{name} = {expr}"
    if "minLength" not in schema:
        parts.append("allow_blank=True")
    parts.extend(_length_kwargs(schema))
    if "pattern" in schema:
        parts.append(
            "regex="
            + pattern_expr(
                str(schema["pattern"]),
                f"{owner}_{name}",
                constants,
            ),
        )
        return f"{name} = serializers.RegexField({', '.join(parts)})"
    return f"{name} = serializers.CharField({', '.join(parts)})"
