"""Юнит-тесты сборщика бандла postman/specs/openapi.yaml.

Синтетические деревья исходников лежат в
``tests/contract/bundle_fixtures/``:
каждый каталог играет роль дерева исходников (та же структура:
root.yaml, paths/, schemas/, parameters.yaml, responses.yaml; контракт
компоновки про форму дерева, а не про конкретный путь в репозитории).
Тесты ошибок сборки копируют эталонное дерево ``happy`` во временный
каталог и подменяют один файл, так что каждое дерево остаётся полным
по структуре.

Для боевых исходников ``postman/specs/`` есть смоук-тест: пересборка
обязана побайтово совпадать с закоммиченным бандлом (дубль CI-проверки
bundle-check).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts.bundle_spec import (
    BundleSpecError,
    build_bundle,
    check_bundle,
    write_bundle,
)

pytestmark = pytest.mark.contract

FIXTURES_ROOT = Path(__file__).resolve().parent / "bundle_fixtures"
# tests/contract/test_bundle_spec.py -> backend/ (два уровня вверх):
# файл живёт в подкаталоге слоя contract.
BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
REAL_SOURCES_ROOT = REPO_ROOT / "postman" / "specs"
REAL_BUNDLE_PATH = REPO_ROOT / "postman" / "specs" / "openapi.yaml"

# Дерево модульных исходников контракта рядом с самим бандлом.
REAL_SOURCES_READY = (REAL_SOURCES_ROOT / "root.yaml").is_file()


def _load(text: str) -> Any:
    """Разбирает YAML-текст (для проверки содержимого бандла)."""
    return yaml.safe_load(text)


def _happy_tree(tmp_path: Path) -> Path:
    """Копия эталонного дерева happy во временный каталог."""
    target = tmp_path / "sources"
    shutil.copytree(FIXTURES_ROOT / "happy", target)
    return target


def _build_failing(
    tmp_path: Path, relative: str, content: str
) -> BundleSpecError:
    """Собирает дерево с подменённым файлом; возвращает ошибку сборки."""
    sources_root = _happy_tree(tmp_path)
    (sources_root / relative).write_text(content, encoding="utf-8")
    with pytest.raises(BundleSpecError) as raised:
        build_bundle(sources_root)
    return raised.value


def test_happy_path_assembles_and_rewrites_refs(tmp_path: Path) -> None:
    """Сквозной сценарий: слияние структуры и перезапись всех ссылок."""
    text = build_bundle(_happy_tree(tmp_path))
    bundle = _load(text)
    login = bundle["paths"]["/api/auth/login/"]["post"]
    schema = login["requestBody"]["content"]["application/json"]["schema"]
    # Перекрёстная ссылка ../schemas/auth.yaml#/LoginIn -> локальная.
    assert schema == {"$ref": "#/components/schemas/LoginIn"}
    # Ссылка на responses.yaml -> #/components/responses/...
    assert login["responses"]["401"] == {
        "$ref": "#/components/responses/Unauthorized",
    }
    # Ссылка на parameters.yaml -> #/components/parameters/...
    parameters = bundle["paths"]["/api/users/"]["get"]["parameters"]
    assert parameters == [{"$ref": "#/components/parameters/Page"}]
    # Внутрифайловая ссылка #/ErrorDetail -> #/components/schemas/...
    error_model = bundle["components"]["schemas"]["ErrorModel"]
    assert error_model["properties"]["detail"] == {
        "$ref": "#/components/schemas/ErrorDetail",
    }
    assert bundle["components"]["schemas"]["LoginWrapped"]["properties"][
        "token"
    ] == {"$ref": "#/components/schemas/LoginOut"}
    # Перекрёстная ссылка ./common.yaml#/ErrorModel -> локальная.
    user_page = bundle["components"]["schemas"]["UserPage"]
    assert user_page["properties"]["error"] == {
        "$ref": "#/components/schemas/ErrorModel",
    }
    responses = bundle["components"]["responses"]["Unauthorized"]
    assert responses["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ErrorModel",
    }
    # Содержимое узлов перенесено без изменений.
    assert error_model["type"] == "object"
    subscriptions = bundle["paths"]["/api/subscriptions/"]["get"]
    assert subscriptions["responses"]["200"]["description"] == "OK"


def test_assembly_order_follows_layout_contract(tmp_path: Path) -> None:
    """Порядок ключей бандла воспроизводит контракт дерева исходников."""
    bundle = _load(build_bundle(_happy_tree(tmp_path)))
    # paths вставляется перед components; остальной порядок из root.
    assert list(bundle) == [
        "openapi",
        "info",
        "servers",
        "paths",
        "components",
    ]
    components = bundle["components"]
    assert list(components) == [
        "securitySchemes",
        "parameters",
        "responses",
        "schemas",
    ]
    # Фиксированный порядок слияния файлов + порядок внутри файлов.
    assert list(bundle["paths"]) == [
        "/api/auth/login/",
        "/api/users/",
        "/api/subscriptions/",
        "/api/mailings/unsubscribe/",
        "/api/uploads/",
        "/api/recipes/",
        "/api/ingredients/",
    ]
    assert list(components["schemas"]) == [
        "ErrorDetail",
        "ErrorModel",
        "LoginIn",
        "LoginOut",
        "LoginWrapped",
        "UserPage",
        "UnsubscribeIn",
        "RecipeStub",
        "UploadStub",
    ]


def test_output_is_deterministic_lf_utf8(tmp_path: Path) -> None:
    """Пересборка тех же исходников даёт те же байты (UTF-8, LF)."""
    sources_root = _happy_tree(tmp_path)
    target = tmp_path / "openapi.yaml"
    write_bundle(sources_root, target)
    first = target.read_bytes()
    write_bundle(sources_root, target)
    assert target.read_bytes() == first
    assert b"\r" not in first
    assert first.endswith(b"\n")
    assert build_bundle(sources_root).encode("utf-8") == first


def test_check_bundle_compares_bytes(tmp_path: Path) -> None:
    """check_bundle: None при совпадении байт, сводка при расхождении."""
    sources_root = _happy_tree(tmp_path)
    target = tmp_path / "openapi.yaml"
    write_bundle(sources_root, target)
    assert check_bundle(sources_root, target) is None
    target.write_text("openapi: 3.0.0\n", encoding="utf-8")
    summary = check_bundle(sources_root, target)
    assert summary is not None
    assert "отличается от пересобранного" in summary
    assert "первое отличие" in summary


def test_cycle_raises_loud_error(tmp_path: Path) -> None:
    """Взаимные ссылки схем: громкая ошибка про цикл в бандле."""
    # LoginIn остаётся: на него ссылается paths/auth.yaml этого дерева.
    text = (
        "LoginIn:\n"
        "  type: object\n"
        "LoopA:\n"
        "  $ref: '#/LoopB'\n"
        "LoopB:\n"
        "  $ref: '#/LoopA'\n"
    )
    error = _build_failing(tmp_path, "schemas/auth.yaml", text)
    assert "Циклическая ссылка" in str(error)
    assert "#/components/schemas/LoopA" in str(error)


def test_missing_file_raises_loud_error(tmp_path: Path) -> None:
    """Ссылка на несуществующий файл: громкая ошибка."""
    error = _build_failing(
        tmp_path,
        "paths/auth.yaml",
        "/api/auth/login/:\n"
        "  post:\n"
        "    responses:\n"
        "      '401':\n"
        "        $ref: '../schemas/nope.yaml#/LoginIn'\n",
    )
    assert "файл не найден" in str(error)


def test_url_ref_raises_loud_error(tmp_path: Path) -> None:
    """URL-$ref (https://): громкая ошибка."""
    error = _build_failing(
        tmp_path,
        "paths/auth.yaml",
        "/api/auth/login/:\n"
        "  post:\n"
        "    responses:\n"
        "      '401':\n"
        "        $ref: 'https://example.com/spec.yaml#/LoginIn'\n",
    )
    assert "URL" in str(error)


def test_absolute_ref_raises_loud_error(tmp_path: Path) -> None:
    """Абсолютный путь в $ref: громкая ошибка."""
    error = _build_failing(
        tmp_path,
        "paths/auth.yaml",
        "/api/auth/login/:\n"
        "  post:\n"
        "    responses:\n"
        "      '401':\n"
        "        $ref: '/etc/spec.yaml#/LoginIn'\n",
    )
    assert "абсолютный путь" in str(error)


def test_ref_outside_sources_root_raises_loud_error(tmp_path: Path) -> None:
    """Ссылка за пределы корня исходников: громкая ошибка."""
    sources_root = _happy_tree(tmp_path)
    (tmp_path / "leak.yaml").write_text("Leaked:\n  type: object\n")
    (sources_root / "paths" / "auth.yaml").write_text(
        "/api/auth/login/:\n"
        "  post:\n"
        "    responses:\n"
        "      '401':\n"
        "        $ref: '../../leak.yaml#/Leaked'\n",
        encoding="utf-8",
    )
    with pytest.raises(BundleSpecError, match="вне корня исходников"):
        build_bundle(sources_root)


def test_dangling_pointer_raises_loud_error(tmp_path: Path) -> None:
    """Указатель на отсутствующий узел файла: громкая ошибка."""
    error = _build_failing(
        tmp_path,
        "paths/auth.yaml",
        "/api/auth/login/:\n"
        "  post:\n"
        "    responses:\n"
        "      '401':\n"
        "        $ref: '../schemas/auth.yaml#/NoSuchSchema'\n",
    )
    assert "не найден" in str(error)


def test_duplicate_key_raises_loud_error(tmp_path: Path) -> None:
    """Одинаковое имя схемы в двух файлах: громкая ошибка слияния."""
    text = (
        FIXTURES_ROOT / "collision" / "schemas" / "uploads.yaml"
    ).read_text(
        encoding="utf-8",
    )
    error = _build_failing(tmp_path, "schemas/uploads.yaml", text)
    assert "Дубликат ключа 'ErrorModel'" in str(error)


def test_unknown_source_file_raises_loud_error(tmp_path: Path) -> None:
    """Файл вне структуры исходников: громкая ошибка (защита от опечаток)."""
    sources_root = _happy_tree(tmp_path)
    (sources_root / "schemas" / "extra.yaml").write_text(
        "Extra:\n  type: object\n",
        encoding="utf-8",
    )
    with pytest.raises(BundleSpecError, match="не входит в структуру"):
        build_bundle(sources_root)


def test_anchors_are_expanded_in_bundle(tmp_path: Path) -> None:
    """Якоря/алиасы исходников раскрываются: бандл самодостаточен."""
    text = build_bundle(FIXTURES_ROOT / "anchors")
    bundle = _load(text)
    schemas = bundle["components"]["schemas"]
    assert schemas["ErrorModelAlias"] == schemas["ErrorModel"]
    # Ни якорей, ни алиасов в тексте бандла быть не должно.
    assert "&base" not in text
    assert "*base" not in text
    assert re.search(r"^[ \t]*[&*]", text, flags=re.MULTILINE) is None


@pytest.mark.skipif(
    not REAL_SOURCES_READY,
    reason="нет postman/specs/root.yaml (модульные исходники контракта)",
)
def test_real_sources_rebuild_matches_committed_bundle() -> None:
    """Смоук по боевым исходникам postman/specs/.

    Пересборка из модульных исходников обязана побайтово совпадать с
    закоммиченным бандлом postman/specs/openapi.yaml, та же проверка,
    что в CI (bundle-check в speclint.yml).
    """
    rebuilt = build_bundle(REAL_SOURCES_ROOT)
    committed = REAL_BUNDLE_PATH.read_text(encoding="utf-8")
    assert rebuilt == committed
