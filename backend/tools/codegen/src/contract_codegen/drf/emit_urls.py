"""Эмиттер urls.py: SimpleRouter и регистрации ViewSet'ов.

Регистрации идут в порядке первого появления тега в спеке. Префикс
"api/v1/users" у двух ViewSet'ов (Users и Subscriptions) не конфликтует:
маршрут элемента несёт lookup_value_regex "[1-9][0-9]*" (задан в
layout), поэтому конкретные пути (me, subscriptions, set_password,
download_shopping_cart, ...) не проглатываются шаблонным маршрутом
элемента при любом порядке регистраций.
"""

from contract_codegen.drf.layout import ViewSetPlan
from contract_codegen.universal.render import RenderConfig


def gen_urls(plans: list[ViewSetPlan], render: RenderConfig) -> str:
    """urls.py - SimpleRouter с регистрацией по плану раскладки."""
    lines: list[str] = [
        "from rest_framework.routers import SimpleRouter",
        "",
        f"from {render.generated_package} import viewsets",
        "",
        "# Регистрации в порядке тегов спеки; маршрут элемента каждого",
        "# ViewSet несёт lookup_value_regex [1-9][0-9]*, поэтому конкретные",
        "# пути (users/me, subscriptions, download_shopping_cart)",
        "# не проглатываются шаблонным маршрутом при любом порядке.",
        "router = SimpleRouter()",
    ]
    for plan in plans:
        lines.append(
            f'router.register("{plan.prefix}", '
            f"viewsets.{plan.class_name}, "
            f'basename="{plan.basename}")',
        )
    body = "\n".join(lines)
    return f"{render.file_header}{body}\n\nurlpatterns = router.urls\n"
