"""Эмиттер urls.py: Router; concrete-пути раньше шаблонных (слой DMR+Django).

Шаблонные пути между собой идут в порядке спеки: при текущих конвертерах
`<int:...>` это безопасно (int не матчит нечисловые сегменты); если
когда-нибудь появятся конфликтующие шаблонные пути разной специфичности —
усложняйте ключ сортировки осознанно.
"""

from typing import Any

from dmr_codegen.dmr.operations import group_ops
from dmr_codegen.universal.render import RenderConfig


def gen_urls(
    operations: list[dict[str, Any]],
    render: RenderConfig,
) -> str:
    """urls.py — Router; concrete-пути идут раньше шаблонных (§8 контракта)."""
    group_order, groups = group_ops(operations)
    concrete_first = sorted(group_order, key=lambda url: "<" in url)
    routes = "\n".join(
        f"        path('{url}', "
        f"controllers.{groups[url][0]['controller']}.as_view(), "
        f"name='{groups[url][0]['op']}'),"
        for url in concrete_first
    )
    imports = (
        "from django.urls import path\n\n"
        "from dmr.routing import Router\n\n"
        f"from {render.generated_package} import controllers\n"
    )
    body = (
        f"router = Router(urls=[\n{routes}\n])\n"
        "urlpatterns = [router.to_urlpatterns()]\n"
    )
    return f"{render.file_header}{imports}\n\n{body}"
