"""Раскладка операций по ViewSet'ам: префиксы, действия, ветвления.

Слой "как устроен транспорт DRF": группирует операции по тегам
(один ViewSet на тег), выводит префикс роутера, стандартные действия
CRUD и кастомные @action. Правила:

- префикс ViewSet - общий сегментный префикс URL всех операций тега
  (api/v1/users для тега Users);
- стандартные маршруты роутера: коллекция (GET -> list, POST -> create)
  и элемент (GET -> retrieve, PATCH -> partial_update, DELETE ->
  destroy) - только когда URL совпадает с "{prefix}/" или
  "{prefix}/<{int}:{lookup}>/" и методы входят в стандартный набор;
- всё остальное - @action: detail=True, если у URL есть path-параметр
  (ровно один, совпадающий с lookup), иначе detail=False; url_path -
  относительные сегменты пути без параметров;
- несколько HTTP-методов одного URL (кроме стандартных комбинаций)
  дают одно действие с ветвлением по request.method: DRF матчинг
  маршрутов не даёт повесить два @action на один url_path;
- lookup_value_regex фиксирован: "[1-9][0-9]*" - целочисленный pk без
  нуля, поэтому конкретные пути (me, subscriptions, ...) не
  проглатываются шаблонным маршрутом элемента.

Результат используется эмиттерами viewsets и urls; набор URL действий
сверяется с операциями спеки (непокрытый URL - ошибка генерации).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from contract_codegen.universal.naming import pascal_camel, snake_case

#: Regex lookup'а элементов: целочисленный pk от 1 (int-конвертер Django
#: пропускает "0", контракт требует минимум 1, поэтому "0" не матчится).
LOOKUP_REGEX = "[1-9][0-9]*"

#: Стандартные действия коллекции: HTTP-метод -> имя метода вьюсета.
_COLLECTION_METHODS: Mapping[str, str] = {"get": "list", "post": "create"}

#: Стандартные действия элемента: HTTP-метод -> имя метода вьюсета.
_ITEM_METHODS: Mapping[str, str] = {
    "get": "retrieve",
    "patch": "partial_update",
    "put": "update",
    "delete": "destroy",
}


@dataclass(frozen=True)
class Branch:
    """Одна операция внутри действия вьюсета (или единственная)."""

    op: dict[str, Any]
    method: str


@dataclass(frozen=True)
class Action:
    """Действие вьюсета: имя метода, декоратор @action, ветвления."""

    name: str
    branches: tuple[Branch, ...]
    #: None - стандартный маршрут роутера (без @action).
    url_path: str | None
    detail: bool | None
    methods: tuple[str, ...]


@dataclass(frozen=True)
class ViewSetPlan:
    """План одного ViewSet: префикс, действия, lookup.

    Auth-карту собирает эмиттер viewsets из ветвлений.
    """

    tag: str
    module: str
    class_name: str
    prefix: str
    basename: str
    lookup: str | None
    actions: tuple[Action, ...]


def _common_prefix(urls: list[str]) -> str:
    """Общий сегментный префикс URL группы (без ведущего слэша)."""
    split = [url.split("/") for url in urls]
    common: list[str] = []
    for parts in zip(*split, strict=False):
        first = parts[0]
        if any(part != first for part in parts):
            break
        common.append(first)
    while common and common[-1] == "":
        # Завершающий слэш URL не часть префикса: он добавляется
        # роутером (SimpleRouter(trailing_slash)).
        common.pop()
    return "/".join(common)


def _viewset_prefix(
    urls: list[str],
    ops: list[dict[str, Any]],
) -> str:
    """Префикс ViewSet: общий префикс URL тега.

    Если общий префикс совпадает с целым URL (тег с одним путём,
    например mailings/unsubscribe), префикс оставляется как есть,
    когда методы группы стандартны для коллекции ({get, post}):
    путь становится коллекцией ViewSet (list/create). Иначе последний
    сегмент уходит из префикса - он становится url_path действия.
    """
    prefix = _common_prefix(urls)
    group_by_url: dict[str, list[str]] = {}
    for op in ops:
        group_by_url.setdefault(str(op["url"]), []).append(str(op["method"]))
    equal_urls = [url for url in group_by_url if url.rstrip("/") == prefix]
    if not equal_urls:
        return prefix
    if all(set(group_by_url[url]) <= {"get", "post"} for url in equal_urls):
        return prefix
    trimmed = prefix.rsplit("/", 1)[0]
    if not trimmed:
        msg = f"префикс {prefix}: последний сегмент уходит целиком"
        raise ValueError(msg)
    return trimmed


def _relative_segments(url: str, prefix: str) -> list[str]:
    """Сегменты URL после префикса; параметр <int:x> -> "[x]"-маркер."""
    tail = url.removeprefix(prefix).strip("/")
    return [part for part in tail.split("/") if part]


def build_layout(
    operations: list[dict[str, Any]],
    *,
    tag_modules: Mapping[str, str],
) -> list[ViewSetPlan]:
    """Собирает планы ViewSet'ов по операциям спеки (в порядке тегов)."""
    by_tag: dict[str, list[dict[str, Any]]] = {}
    for op in operations:
        by_tag.setdefault(str(op["tags"][0]), []).append(op)
    plans: list[ViewSetPlan] = []
    for tag, ops in by_tag.items():
        plans.append(_build_plan(tag, ops, tag_modules=tag_modules))
    _assert_full_coverage(operations, plans)
    return plans


def _build_plan(
    tag: str,
    ops: list[dict[str, Any]],
    *,
    tag_modules: Mapping[str, str],
) -> ViewSetPlan:
    """План одного тега: префикс, lookup, действия по группам URL."""
    urls = [str(op["url"]) for op in ops]
    prefix = _viewset_prefix(urls, ops)
    if not prefix:
        msg = f"тег {tag}: общий префикс URL не найден ({urls})"
        raise ValueError(msg)
    lookups = {param["name"] for op in ops for param in op["path_params"]}
    if len(lookups) > 1:
        msg = f"тег {tag}: несколько path-параметров {sorted(lookups)}"
        raise ValueError(msg)
    lookup = next(iter(lookups), None)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for op in ops:
        grouped.setdefault(str(op["url"]), []).append(op)
    actions: list[Action] = []
    for url, group in grouped.items():
        actions.extend(_build_actions(url, group, prefix, lookup))
    module = tag_modules.get(tag, snake_case(tag))
    return ViewSetPlan(
        tag=tag,
        module=module,
        class_name=f"{pascal_camel(tag)}ViewSet",
        prefix=prefix,
        basename=snake_case(tag),
        lookup=lookup,
        actions=tuple(actions),
    )


def _build_actions(
    url: str,
    group: list[dict[str, Any]],
    prefix: str,
    lookup: str | None,
) -> list[Action]:
    """Действия одной группы URL: стандартные маршруты или @action."""
    methods = [str(op["method"]) for op in group]
    if url == f"{prefix}/" and set(methods) <= set(_COLLECTION_METHODS):
        return [_standard(group, _COLLECTION_METHODS)]
    if (
        lookup is not None
        and url == f"{prefix}/<int:{lookup}>/"
        and set(methods) <= set(_ITEM_METHODS)
    ):
        return [_standard(group, _ITEM_METHODS)]
    return [_custom_action(url, group, prefix, lookup)]


def _standard(
    group: list[dict[str, Any]],
    mapping: Mapping[str, str],
) -> Action:
    """Стандартные действия роутера: по методу на операцию."""
    branches = tuple(
        Branch(op=op, method=mapping[str(op["method"])]) for op in group
    )
    return Action(
        name=branches[0].method,
        branches=branches,
        url_path=None,
        detail=None,
        methods=tuple(str(op["method"]) for op in group),
    )


def _custom_action(
    url: str,
    group: list[dict[str, Any]],
    prefix: str,
    lookup: str | None,
) -> Action:
    """@action: имя и url_path из относительных сегментов пути."""
    segments = [
        part
        for part in _relative_segments(url, prefix)
        if not (part.startswith("<int:") and part.endswith(">"))
    ]
    if not segments:
        msg = f"URL {url}: нет сегментов для url_path (префикс {prefix})"
        raise ValueError(msg)
    url_path = "/".join(segments)
    name = "_".join(segments).replace("-", "_")
    path_params = [p for op in group for p in op["path_params"]]
    if path_params:
        if (
            lookup is None
            or len(path_params) != len(group)
            or any(str(p["name"]) != lookup for p in path_params)
        ):
            msg = f"URL {url}: ожидается ровно lookup-параметр {lookup}"
            raise ValueError(msg)
        return Action(
            name=name,
            branches=tuple(Branch(op=op, method=name) for op in group),
            url_path=url_path,
            detail=True,
            methods=tuple(str(op["method"]) for op in group),
        )
    return Action(
        name=name,
        branches=tuple(Branch(op=op, method=name) for op in group),
        url_path=url_path,
        detail=False,
        methods=tuple(str(op["method"]) for op in group),
    )


def _assert_full_coverage(
    operations: list[dict[str, Any]],
    plans: list[ViewSetPlan],
) -> None:
    """Каждый URL операции должен попасть в маршрут одного ViewSet."""
    covered: set[str] = set()
    for plan in plans:
        for action in plan.actions:
            for branch in action.branches:
                covered.add(str(branch.op["url"]))
    missing = sorted(
        {str(op["url"]) for op in operations} - covered,
    )
    if missing:
        msg = f"URL вне маршрутов ViewSet'ов: {missing}"
        raise ValueError(msg)


__all__ = [
    "Action",
    "Branch",
    "ViewSetPlan",
    "build_layout",
]
