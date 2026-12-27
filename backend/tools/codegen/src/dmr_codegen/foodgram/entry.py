"""Проектная привязка кодогенератора foodgram: пути и RenderConfig.

Замена прежнего ``scripts/codegen.py``. Запуск: консольный скрипт
``foodgram-codegen`` (backend pyproject [project.scripts]) или шим
``python -m scripts.codegen``.

BACKEND_ROOT ищется маркером ``src/foodgram`` вверх по дереву, а не
фиксированным ``parents[N]``: пакет живёт в ``tools/codegen/src`` на
4 уровня глубже прежнего ``scripts/``, а mutmut копирует пакет в
``mutants/tools/codegen/src`` - относительная глубина в копии другая
(см. [mutmut] в backend/setup.cfg и .github/workflows/mutation-nightly.yml).
"""

from pathlib import Path

from dmr_codegen.cli import main
from dmr_codegen.universal.render import CodegenConfig, RenderConfig

__all__ = ["BACKEND_ROOT", "CONFIG", "REPO_ROOT", "main"]

GEN_PKG = "api.generated"


def _find_backend_root() -> Path:
    """Ближайший предок с ``src/foodgram``: боевое дерево или mutants."""
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "src" / "foodgram").is_dir():
            return candidate
    msg = (
        "Не найден корень backend (каталог с src/foodgram) вверх по"
        " дереву от dmr_codegen.foodgram.entry"
    )
    raise SystemExit(msg)


BACKEND_ROOT: Path = _find_backend_root()
REPO_ROOT: Path = BACKEND_ROOT.parent

CONFIG: CodegenConfig = CodegenConfig(
    cwd=BACKEND_ROOT,
    spec_path=REPO_ROOT / "postman" / "specs" / "openapi.yaml",
    #: Доменная логика разложена по приложениям: logic.py на верхнем
    #: уровне каждого пакета src/ (foodgram - root-app auth/users,
    #: recipes и cart - пакеты верхнего уровня; см.
    #: src/foodgram/models.py - почему auth остался в корне).
    services_glob="src/*/logic.py",
    out_dir=BACKEND_ROOT / "src" / "api" / "generated",
    render=RenderConfig(
        file_header=(
            '"""Автогенерируется codegen.py — не править руками."""\n\n'
        ),
        token_prefix="Token",
        auth_token_attr="auth_token",
        generated_package=GEN_PKG,
        schemas_module=f"{GEN_PKG}.schemas",
        contracts_module=f"{GEN_PKG}.contracts",
        runtime_module=f"{GEN_PKG}.runtime",
        actor_module=f"{GEN_PKG}.actor",
        # Домен "пользователи и авторизация" остаётся в корневом
        # приложении foodgram (см. src/foodgram/models.py): runtime.py
        # импортирует оттуда AuthToken - документированное исключение.
        auth_infra_module="foodgram.infra.auth",
        token_auth_module="api.token_auth",
        renderers_module="api.renderers",
        resolve_module="foodgram.infra.di",
        models_module="foodgram.models",
        content_disposition='attachment; filename="shopping-list.pdf"',
    ),
)

if __name__ == "__main__":
    main(CONFIG)
