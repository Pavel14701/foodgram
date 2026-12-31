"""Тест-регрессия изоляции сгенерированного слоя (контракт и домен).

Сгенерированный слой - только HTTP-контракт: сериализаторы и ViewSet'ы
(serializers/*, viewsets/*), реестры контрактов, схем, роутинга и auth
(contracts.py, schemas.py, urls.py, auth.py). Он должен быть строго
изолирован от БД (моделей) и доменной логики (logic.py приложений):
единственный разрешённый способ взаимодействия с доменом - Port-протоколы
через RUNTIME.resolve.

Правила:

- строгие файлы (STRICT_FILES) импортируют только: сгенерированных
  соседей (api.generated.*), каркас DRF (rest_framework), рукописный
  клей (api.pagination/renderers/serialization/views), msgspec, typing,
  http, django.http. Любой другой импорт - ошибка;
- швы (actor.py, middleware.py, runtime.py) - документированные точки
  стыковки, у каждого свой белый список (SEAM_ALLOWED_ROOTS):
  actor.py - чистые msgspec-структуры, middleware.py - http-объекты
  Django и сгенерированные соседи, runtime.py - DI-контейнер и
  token-auth;
- сгенерированный слой не импортирует модели вовсе (белый список
  ALLOWED_MODEL_IMPORTS пуст): пользователя и токен ищет рукописный
  api/token_auth.py через foodgram.infra.auth. Любой *.models-импорт в
  сгенерированном коде - регрессия изоляции;
- ViewSet'ы резолвят сервисы только под Port-протоколами
  (``RUNTIME.resolve(*ServicePort)``): concrete-классы и модули logic
  им не видны.

Тест - чистый AST-скан (Django не нужен): читает src/api/generated
рабочего дерева через BACKEND_ROOT из contract_codegen.foodgram.entry.
"""

import ast

from contract_codegen.foodgram.entry import BACKEND_ROOT

GENERATED_DIR = BACKEND_ROOT / "src" / "api" / "generated"

#: Импорт моделей, разрешённый в runtime.py: (модуль, {имена}).
#: Новый runtime.py токен-модель не импортирует вовсе (пользователя и
#: токен ищет foodgram.infra.auth): пустой белый список - регрессия
#: "runtime снова увидел модели" ловится здесь.
ALLOWED_MODEL_IMPORTS: dict[str, frozenset[str]] = {}

#: Строгие файлы: белый список корней импортов (префикс модуля).
#: Ничего сверх списка - ошибка; модели (*.models), logic (*.logic),
#: django.db и внутренности доменных приложений (recipes.*, cart.*)
#: попадают под запрет автоматически.
STRICT_ALLOWED_ROOTS: frozenset[str] = frozenset(
    {
        "api.generated",  # сгенерированные соседи
        "rest_framework",  # каркас DRF (rest_framework, rest_framework.*)
        "api.pagination",  # рукописный конверт пагинации контракта
        "api.renderers",  # рукописный рендерер бинарных ответов
        "api.serialization",  # рукописные базы сериализаторов
        "api.views",  # рукописная база ViewSet'ов
        "msgspec",
        "typing",
        "http",
        "django.http",
    },
)

#: urls.py: дополнительно разрешён роутинг DRF.
URLS_ALLOWED_ROOTS = STRICT_ALLOWED_ROOTS | {"rest_framework"}

#: Швы аутентификации/инфраструктуры: файл -> белый список корней.
SEAM_ALLOWED_ROOTS: dict[str, frozenset[str]] = {
    # Actor-структуры - чистые данные.
    "actor.py": frozenset({"msgspec", "typing"}),
    # Middleware - только http-объекты Django и рантайм-соседи.
    "middleware.py": frozenset(
        {"collections.abc", "django.http", "api.generated"},
    ),
    # runtime.py - документированный шов: DI-контейнер + token-auth.
    "runtime.py": frozenset(
        {
            "typing",
            "api.generated",
            "api.token_auth",
            "foodgram.infra.auth",
            "foodgram.infra.di",
        },
    ),
}

STRICT_FILES: tuple[str, ...] = (
    # сериализаторы и ViewSet'ы: по модулю на группу схем/тегов
    "serializers/auth.py",
    "serializers/common.py",
    "serializers/mailings.py",
    "serializers/recipes.py",
    "serializers/uploads.py",
    "serializers/users.py",
    "serializers/queries.py",
    "viewsets/auth.py",
    "viewsets/catalog.py",
    "viewsets/mailings.py",
    "viewsets/recipes.py",
    "viewsets/subscriptions.py",
    "viewsets/uploads.py",
    "viewsets/users.py",
    # реестры binary/webhooks эмитятся только при наличии разделов в спеке
    "contracts.py",
    "schemas.py",
    "urls.py",
    "auth.py",
)


def _module_roots(tree: ast.Module) -> list[tuple[str, int]]:
    """Абсолютные импорты файла: (модуль-корень, строка).

    ImportFrom уровня > 0 (относительные импорты) - нарушение сразу:
    сгенерированный код их не использует.
    """
    found: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((alias.name, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0 or node.module is None:
                continue  # относительный импорт ловится отдельным тестом
            found.append((node.module, node.lineno))
    return found


def _violates(module: str, allowed_roots: frozenset[str]) -> bool:
    """Модуль вне белого списка: ни один разрешённый корень - префикс."""
    return not any(
        module == root or module.startswith(f"{root}.")
        for root in allowed_roots
    )


def _category_hint(module: str) -> str:
    """Подсказка, какая именно граница нарушена (для сообщения)."""
    tail = module.rsplit(".", 1)[-1]
    if tail == "models":
        return " (импорт моделей домена - запрещён)"
    if tail == "logic":
        return " (импорт доменной логики - запрещён)"
    if module == "django.db" or module.startswith("django.db."):
        return " (django.db - слой БД - запрещён)"
    if module.startswith(("recipes", "cart")):
        return " (внутренности доменного приложения - запрещены)"
    return ""


def _assert_whitelist(
    file_name: str,
    allowed: frozenset[str],
    *,
    exempt_models: bool = False,
) -> None:
    """Все абсолютные импорты файла - в белом списке корней.

    ``exempt_models=True`` - только для шва runtime.py: импорты
    ``*.models`` пропускаются здесь, потому что их содержимое поимённо
    закрепляет отдельная проверка (_assert_runtime_model_imports).
    Для всех остальных файлов exempt_models=False: любой импорт моделей
    нарушает белый список и падает с подсказкой про границу.
    """
    tree = ast.parse((GENERATED_DIR / file_name).read_text(encoding="utf-8"))
    bad = [
        (module, lineno)
        for module, lineno in _module_roots(tree)
        if not (exempt_models and module.rsplit(".", 1)[-1] == "models")
        and _violates(module, allowed)
    ]
    assert not bad, (
        f"{file_name}: сгенерированный слой изолирован от домена, "
        "импорты вне белого списка: "
        + "; ".join(f"строка {n}: {m}{_category_hint(m)}" for m, n in bad)
    )


def _assert_runtime_model_imports() -> None:
    """runtime.py: ни одного импорта моделей (белый список пуст).

    Новый runtime.py токен-модель не видит: пользователя и токен ищет
    рукописный api/token_auth.py. Появление *.models в runtime.py или
    другом сгенерированном файле - регрессия изоляции.
    """
    tree = ast.parse(
        (GENERATED_DIR / "runtime.py").read_text(encoding="utf-8"),
    )
    seen: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (
            node.level == 0
            and node.module is not None
            and node.module.rsplit(".", 1)[-1] == "models"
        ):
            seen.setdefault(node.module, set()).update(
                alias.name for alias in node.names
            )
    assert seen == ALLOWED_MODEL_IMPORTS, (
        "runtime.py: импорт моделей не разрешён, белый список пуст "
        f"{ALLOWED_MODEL_IMPORTS}: найдено {seen} - токен ищет "
        "рукописный api/token_auth.py, доменные модели сгенерированному "
        "слою не видны"
    )


def _assert_viewsets_resolve_ports_only() -> None:
    """ViewSet'ы получают сервисы только под Port-протоколами."""
    for file_path in sorted((GENERATED_DIR / "viewsets").glob("*.py")):
        tree = ast.parse(file_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not (
                isinstance(func, ast.Attribute)
                and func.attr == "resolve"
                and isinstance(func.value, ast.Name)
                and func.value.id == "RUNTIME"
            ):
                continue
            assert len(node.args) == 1 and isinstance(
                node.args[0],
                ast.Name,
            ), (
                f"{file_path.name}, строка {node.lineno}: resolve должен "
                "получать одно имя Port-протокола"
            )
            port_name = node.args[0].id
            assert port_name.endswith("Port"), (
                f"{file_path.name}, строка {node.lineno}: сервис резолвится "
                f"вне Port-протокола: {port_name} - доменные классы и "
                "logic-модулы ViewSet'ам не видны"
            )


def _assert_no_relative_imports() -> None:
    """Сгенерированный код не использует относительные импорты."""
    for file_path in sorted(GENERATED_DIR.rglob("*.py")):
        tree = ast.parse(file_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            assert not (isinstance(node, ast.ImportFrom) and node.level > 0), (
                f"{file_path.name}, строка {node.lineno}: относительный "
                "импорт в сгенерированном коде запрещён"
            )


def test_generated_layer_isolated_from_domain() -> None:
    """Сгенерированный слой не знает ни моделей, ни logic-модулей."""
    assert GENERATED_DIR.is_dir(), (
        f"нет каталога сгенерированного слоя: {GENERATED_DIR}"
    )
    for file_name in STRICT_FILES:
        allowed = (
            URLS_ALLOWED_ROOTS
            if file_name == "urls.py"
            else (STRICT_ALLOWED_ROOTS)
        )
        _assert_whitelist(file_name, allowed)
    for file_name, allowed in SEAM_ALLOWED_ROOTS.items():
        _assert_whitelist(file_name, allowed, exempt_models=True)
    _assert_runtime_model_imports()
    _assert_viewsets_resolve_ports_only()
    _assert_no_relative_imports()
