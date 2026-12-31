"""Юнит-тесты валидаций и защит кодогенератора (contract_codegen)."""

from pathlib import Path
from typing import Any

import pytest

from contract_codegen.drf.engine import resolve_service_files
from contract_codegen.drf.wiring import wire_call_args
from contract_codegen.universal.emit_schemas import gen_schemas
from contract_codegen.universal.introspect import (
    ServiceMethod,
    collect_service_methods,
)
from contract_codegen.universal.pymap import (
    annotated_type,
    assert_supported,
    py_type,
    valid_pattern,
)
from contract_codegen.universal.render import CodegenConfig, RenderConfig


def test_gen_schemas_detects_cyclic_refs() -> None:
    """Циклические $ref между схемами отклоняются с явным ValueError."""
    spec: dict[str, Any] = {
        "components": {
            "schemas": {
                "NodeA": {
                    "type": "object",
                    "properties": {
                        "b": {"$ref": "#/components/schemas/NodeB"},
                    },
                },
                "NodeB": {
                    "type": "object",
                    "properties": {
                        "a": {"$ref": "#/components/schemas/NodeA"},
                    },
                },
            },
        },
    }

    with pytest.raises(ValueError, match="Циклические"):
        gen_schemas(spec, skip_schemas=frozenset(), file_header="")


@pytest.mark.parametrize("bad_key", ["allOf", "not", "patternProperties"])
def test_assert_supported_rejects_unsupported_json_schema_keys(
    bad_key: str,
) -> None:
    """Неподдерживаемые ключи JSON Schema вызывают ошибку генерации."""
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "field": {bad_key: [{"type": "string"}]},
        },
    }

    with pytest.raises(ValueError, match=bad_key):
        assert_supported(schema, "схема Broken")


@pytest.mark.parametrize("union_key", ["anyOf", "oneOf"])
def test_py_type_supports_unions_with_constraints(union_key: str) -> None:
    """anyOf/oneOf и type-списки собираются в валидные Python union'ы."""
    assert py_type({}, {"type": ["string", "integer"]}) == "str | int"
    assert (
        annotated_type(
            {},
            {"type": ["string", "null"], "minLength": 1},
            where="field",
        )
        == "Annotated[str, msgspec.Meta(min_length=1)] | None"
    )
    assert (
        py_type(
            {},
            {
                union_key: [
                    {"type": "string", "minLength": 2},
                    {"type": "integer"},
                    {"type": "null"},
                ],
            },
            where="field",
        )
        == "Annotated[str, msgspec.Meta(min_length=2)] | int | None"
    )


def test_py_type_rejects_ambiguous_msgspec_unions() -> None:
    """Неоднозначные для msgspec union'ы (int|float, Struct|Struct) падают."""
    with pytest.raises(ValueError, match=r"int \| float"):
        py_type({}, {"type": ["integer", "number"]}, where="bad_num")

    spec: dict[str, Any] = {
        "components": {
            "schemas": {
                "Cat": {"type": "object", "properties": {}},
                "Dog": {"type": "object", "properties": {}},
            },
        },
    }
    with pytest.raises(ValueError, match="Struct"):
        py_type(
            spec,
            {
                "oneOf": [
                    {"$ref": "#/components/schemas/Cat"},
                    {"$ref": "#/components/schemas/Dog"},
                ],
            },
            where="pet",
        )


def test_valid_pattern_accepts_valid_and_rejects_broken_regex() -> None:
    """valid_pattern пропускает валидный regex и падает на битой регулярке."""
    assert valid_pattern(r"^\d+$", "test_field") == r"^\d+$"

    with pytest.raises(ValueError, match="не компилируется"):
        valid_pattern("[unclosed-group", "test_field")


def test_py_type_maps_binary_format_to_bytes() -> None:
    """format: binary маппится в bytes."""
    result = py_type({}, {"type": "string", "format": "binary"})
    assert result == "bytes"


def test_collect_service_methods_enforces_kw_only_and_uniqueness(
    tmp_path: Path,
) -> None:
    """AST-скан требует kw-only аргументы и уникальность имён методов."""
    bad_svc = tmp_path / "orders.py"
    bad_svc.write_text(
        "class OrdersService:\n"
        "    def create_order(self, actor, command) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="kw-only"):
        collect_service_methods([bad_svc])

    bad_svc.write_text(
        "class OrdersService:\n"
        "    def shared_op(self) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )
    dup_svc = tmp_path / "billing.py"
    dup_svc.write_text(
        "class BillingService:\n"
        "    def shared_op(self) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="неоднозначна"):
        collect_service_methods([bad_svc, dup_svc])


def _glob_config(cwd: Path, services_glob: str) -> CodegenConfig:
    """Минимальный CodegenConfig для тестов резолвера glob-а сервисов."""
    return CodegenConfig(
        cwd=cwd,
        spec_path=cwd / "spec.yaml",
        services_glob=services_glob,
        out_dir=cwd / "out",
        render=RenderConfig(
            file_header="",
            token_prefix="Token",
            auth_token_attr="auth_token",
            generated_package="gen",
            schemas_module="gen.schemas",
            contracts_module="gen.contracts",
            runtime_module="gen.runtime",
            actor_module="gen.actor",
            auth_infra_module="infra.auth",
            token_auth_module="api.token_auth",
            serialization_module="api.serialization",
            pagination_module="api.pagination",
            views_module="api.views",
            resolve_module="infra.di",
            content_disposition="",
            serializer_modules={"": "schemas"},
            viewset_modules={},
        ),
    )


def test_resolve_service_files_discovers_multiple_apps(tmp_path: Path) -> None:
    """Glob находит logic.py всех доменных приложений (layout src/*).

    Проектный layout: доменная логика живёт в ``<app>/logic.py`` на
    верхнем уровне каждого пакета (src/foodgram, src/recipes, src/cart).
    Резолвер обязан собрать файлы всех приложений, а уникальность имён
    методов остаётся глобальной на проект. В одном файле могут жить
    несколько сервисных классов (recipes: RecipesService +
    CatalogService) - интроспектор обязан собрать методы обоих.
    """
    foodgram_pkg = tmp_path / "src" / "foodgram"
    recipes_pkg = tmp_path / "src" / "recipes"
    cart_pkg = tmp_path / "src" / "cart"
    foodgram_pkg.mkdir(parents=True)
    recipes_pkg.mkdir(parents=True)
    cart_pkg.mkdir(parents=True)
    (foodgram_pkg / "logic.py").write_text(
        "class AuthUsersService:\n"
        "    def login(self, *, command) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )
    (recipes_pkg / "logic.py").write_text(
        "class RecipesService:\n"
        "    def create_recipe(self, *, actor, command) -> None:\n"
        "        pass\n"
        "\n"
        "\n"
        "class CatalogService:\n"
        "    def list_tags(self) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )
    (cart_pkg / "logic.py").write_text(
        "class CartService:\n"
        "    def add_favorite(self, *, actor, command) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )

    config = _glob_config(tmp_path, "src/*/logic.py")
    matched = resolve_service_files(config)
    assert {path.parent.name for path in matched} == {
        "foodgram",
        "recipes",
        "cart",
    }, "glob обязан находить logic.py всех трёх приложений"
    # Порядок - детерминированный (сортировка по полному пути).
    assert matched == sorted(matched)

    methods = collect_service_methods(matched)
    assert set(methods) == {
        "login",
        "create_recipe",
        "list_tags",
        "add_favorite",
    }
    assert methods["login"].service == "AuthUsersService"
    assert methods["create_recipe"].service == "RecipesService"
    assert methods["list_tags"].service == "CatalogService"
    assert methods["add_favorite"].service == "CartService"
    # module - stem файла: у всех доменных модулей он одинаковый (logic),
    # класс-носитель различает сервисы.
    assert methods["login"].module == "logic"
    assert methods["list_tags"].module == "logic"


def test_resolve_service_files_fails_loudly_on_zero_matches(
    tmp_path: Path,
) -> None:
    """Glob с нулём совпадений - SystemExit с подсказкой, не тихий пропуск."""
    config = _glob_config(tmp_path, "src/*/logic.py")
    with pytest.raises(SystemExit, match="не нашёл ни одного файла"):
        resolve_service_files(config)


def test_wire_call_args_detects_unconsumed_params() -> None:
    """Автосвязка падает, если query-параметр не принят методом сервиса."""
    op: dict[str, Any] = {
        "op": "listItems",
        "auth": "public",
        "body": None,
        "query_params": [{"name": "limit", "schema": {"type": "integer"}}],
        "path_params": [],
        "service_method": "list_items",
    }
    method = ServiceMethod(
        name="list_items",
        module="items",
        service="ItemsService",
        params=(),
    )

    with pytest.raises(ValueError, match="не потреблены параметры"):
        wire_call_args({}, op, method)
