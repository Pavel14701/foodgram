"""Эмиттер webhooks.py: реестр исходящих событий из секции webhooks спеки."""

from typing import Any

from contract_codegen.universal.render import RenderConfig


def _extract_webhook_ref(hook_name: str, hook_item: dict[str, Any]) -> str:
    post: dict[str, Any] | None = hook_item.get("post")
    if not isinstance(post, dict):
        msg = f"webhook {hook_name}: ожидается операция post"
        raise ValueError(msg)
    content = post.get("requestBody", {}).get("content", {})
    schema = content.get("application/json", {}).get("schema", {})
    ref = schema.get("$ref")
    if not isinstance(ref, str) or not ref.startswith("#/components/schemas/"):
        msg = f"webhook {hook_name}: ожидается $ref на components.schemas"
        raise ValueError(msg)
    return ref.split("/")[-1]


def gen_webhooks(spec: dict[str, Any], render: RenderConfig) -> str | None:
    """Генерирует webhooks.py с union-типом и словарём схем событий.

    Раздел webhooks в спеке отсутствует или пуст - файл не создаётся:
    пустой реестр никем не потребляется.
    """
    raw_hooks: dict[str, Any] | None = spec.get("webhooks", {})
    if not isinstance(raw_hooks, dict) or not raw_hooks:
        return None
    entries = sorted(
        (name, _extract_webhook_ref(name, item))
        for name, item in raw_hooks.items()
    )
    schema_names = sorted({schema_name for _, schema_name in entries})
    imports = [
        "from typing import Final",
        "",
        f"from {render.schemas_module} import (",
        *(f"    {name}," for name in schema_names),
        ")",
    ]
    union_expr = " | ".join(schema_names)
    mapping_lines = [
        f'    "{hook_name}": {schema_name},'
        for hook_name, schema_name in entries
    ]
    body = [
        f"type WebhookPayload = {union_expr}",
        "",
        "WEBHOOK_SCHEMAS: Final[dict[str, type[object]]] = {",
        *mapping_lines,
        "}",
    ]
    return (
        f"{render.file_header}"
        + "\n".join(imports)
        + "\n\n\n"
        + "\n".join(body)
        + "\n"
    )
