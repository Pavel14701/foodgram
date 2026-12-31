"""Эмиттер констант бинарных каналов из x-binary-channels спеки."""

from typing import Any, TypeIs

from contract_codegen.universal.render import RenderConfig


def _is_channel_cfg(value: object) -> TypeIs[dict[str, Any]]:
    """Сужает Any-ноду из JSON до словаря конфига канала."""
    return isinstance(value, dict)


def _read_binary_section(spec: dict[str, Any]) -> dict[str, Any] | None:
    raw: dict[str, Any] | None = spec.get("x-binary-channels")
    if not isinstance(raw, dict) or not isinstance(raw.get("channels"), dict):
        return None
    return raw


def _sorted_channels(raw: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    channels: dict[str, Any] = raw["channels"]
    return sorted(
        (name, cfg) for name, cfg in channels.items() if _is_channel_cfg(cfg)
    )


def gen_binary_py(spec: dict[str, Any], render: RenderConfig) -> str | None:
    """Генерирует generated/binary_protocol.py из x-binary-channels.

    Секция ``x-binary-channels`` в спеке отсутствует - файл не создаётся:
    пустой реестр никем не потребляется.
    """
    raw = _read_binary_section(spec)
    if raw is None:
        return None
    channels = _sorted_channels(raw)
    channel_lines = [f"    {name!r}: {cfg!r}," for name, cfg in channels]
    return (
        f"{render.file_header}"
        "from typing import Any, Final\n"
        "\n"
        f"BINARY_PROTOCOL_VERSION: Final = {int(raw['version'])}\n"
        f"BINARY_TYPE: Final = {raw['binary_type']!r}\n"
        f"BINARY_HEADER_BYTES: Final = {int(raw['header_bytes'])}\n"
        f"MAX_CHAT_BODY_BYTES: Final = {int(raw['max_chat_body_bytes'])}\n"
        f"STREAM_CHUNK_BYTES: Final = {int(raw['stream_chunk_bytes'])}\n"
        f"HIGH_WATERMARK_BYTES: Final = {int(raw['high_watermark_bytes'])}\n"
        f"LOW_WATERMARK_BYTES: Final = {int(raw['low_watermark_bytes'])}\n"
        "\n"
        "BINARY_CHANNELS: Final[dict[str, dict[str, Any]]] = {\n"
        + "\n".join(channel_lines)
        + "\n}\n"
    )
