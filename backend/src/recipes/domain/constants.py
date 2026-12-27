"""Константы домена "каталог и рецепты".

Лимиты, префиксы ключей, допустимые content_type'ы, форматы ключей
storage и прочие неизменяемые параметры - в одном месте, чтобы политика
была видна целиком: upload-политика (recipes.services.uploads), резолв
состава (recipes.services.ingredients) и slug'и (recipes.repositories.
slugs) читают отсюда.
"""

import re
from typing import Final

UUID_RE: Final[re.Pattern[str]] = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
)
IMAGE_KEY_RE: Final[re.Pattern[str]] = re.compile(
    r"^recipes/(?P<user_id>\d+)/"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    r"\.(?:png|jpe?g|webp|gif)$",
)
ATTACHMENT_KEY_RE: Final[re.Pattern[str]] = re.compile(
    r"^recipes/(?P<user_id>\d+)/attachments/"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    r"\.(?:png|jpe?g|webp|avif|mp4|webm)$",
)

#: Лимиты presign (per-purpose); для recipe_attachment лимит зависит от
#: content_type (см. ATTACHMENT_CONTENT_TYPE_LIMITS).
PURPOSE_LIMITS: Final[dict[str, int]] = {
    "recipe_image": 10 * 1024 * 1024,
    "avatar": 2 * 1024 * 1024,
}
PURPOSE_PREFIXES: Final[dict[str, str]] = {
    "recipe_image": "recipes",
    "avatar": "avatars",
    "recipe_attachment": "recipes",
}
ATTACHMENT_CONTENT_TYPE_LIMITS: Final[dict[str, int]] = {
    "image/jpeg": 10 * 1024 * 1024,
    "image/png": 10 * 1024 * 1024,
    "image/webp": 10 * 1024 * 1024,
    "image/avif": 10 * 1024 * 1024,
    "video/mp4": 100 * 1024 * 1024,
    "video/webm": 100 * 1024 * 1024,
}
#: "Картиночные" purpose: recipe_image и avatar (AVIF конвертирует клиент).
IMAGE_CONTENT_TYPES: Final[frozenset[str]] = frozenset(
    {"image/png", "image/jpeg", "image/webp", "image/gif", "image/avif"},
)
#: Допустимые content_type вложений рецепта (изображения + видео).
ATTACHMENT_CONTENT_TYPES: Final[frozenset[str]] = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/avif",
        "video/mp4",
        "video/webm",
    },
)
CONTENT_TYPE_EXT: Final[dict[str, str]] = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/avif": "avif",
    "video/mp4": "mp4",
    "video/webm": "webm",
}
#: Время жизни presign-ссылки (совпадает с expires_in тестов).
PRESIGN_EXPIRES_SECONDS: Final[int] = 300

TAG_SLUG_MAX_LENGTH: Final[int] = 64
TAG_SLUG_SUFFIX_LENGTH: Final[int] = 8
#: Минимум строк в группе взаимозаменяемых альтернатив.
MIN_GROUP_ROWS: Final[int] = 2
