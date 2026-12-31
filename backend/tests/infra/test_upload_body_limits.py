"""Статические тесты лимитов тела nginx (регрессия 413 на загрузках).

storage-proxy дев-стенда без client_max_body_size резал presigned-PUT
дефолтом nginx (1m): JPEG 1.58 МБ падал с 413. Лимит тела каждого
proxy-конфига на пути загрузок должен покрывать максимум контракта -
видео-вложение 100 MiB
(recipes.domain.constants.ATTACHMENT_CONTENT_TYPE_LIMITS).
"""

import re
from pathlib import Path
from typing import Final

import pytest

from recipes.domain.constants import (
    ATTACHMENT_CONTENT_TYPE_LIMITS,
    PURPOSE_LIMITS,
)

pytestmark = pytest.mark.infra

# tests/infra/test_upload_body_limits.py -> корень репозитория
# (три уровня вверх: файл живёт в подкаталоге слоя).
REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[3]

#: Минимальный допустимый client_max_body_size: максимум контракта
#: по всем purpose и content_type вложений (видео - 100 MiB).
CONTRACT_MAX_BODY_BYTES: Final[int] = max(
    *ATTACHMENT_CONTENT_TYPE_LIMITS.values(),
    *PURPOSE_LIMITS.values(),
)

#: Директива client_max_body_size с nginx-суффиксом k/m/g.
BODY_SIZE_DIRECTIVE_RE: Final[re.Pattern[str]] = re.compile(
    r"^\s*client_max_body_size\s+(\d+)([kKmMgG]?)\s*;",
    re.MULTILINE,
)

#: Суффикс единицы nginx -> множитель в байты (без суффикса - байты).
UNIT_MULTIPLIERS: Final[dict[str, int]] = {
    "": 1,
    "k": 1024,
    "m": 1024**2,
    "g": 1024**3,
}

#: proxy-конфиг дев-стенда маунтится в контейнер storage-proxy и живёт
#: в дереве бэкенда всегда. Прод-конфиги лежат в infra/ - в образе
#: бэкенда её нет, там тесты скипаются.
STORAGE_PROXY_CONF: Final[Path] = (
    REPO_ROOT / "backend" / "docker" / "storage-proxy" / "default.conf"
)
GATEWAY_PROD_CONF: Final[Path] = REPO_ROOT / "infra" / "gateway.prod.conf"
NGINX_HOST_CONF: Final[Path] = REPO_ROOT / "infra" / "nginx-host.conf"


def _infra_skip_mark() -> pytest.MarkDecorator:
    """Маркер skip для infra-конфигов вне дерева бэкенда."""
    return pytest.mark.skipif(
        not (REPO_ROOT / "infra").is_dir(),
        reason="infra/ недоступна: тесты запущены внутри образа бэкенда",
    )


@pytest.mark.parametrize(
    "conf_path",
    (
        STORAGE_PROXY_CONF,
        pytest.param(GATEWAY_PROD_CONF, marks=_infra_skip_mark()),
        pytest.param(NGINX_HOST_CONF, marks=_infra_skip_mark()),
    ),
)
def test_body_limit_covers_upload_contract(conf_path: Path) -> None:
    """client_max_body_size есть и не меньше максимума контракта."""
    directive_matches = list(
        BODY_SIZE_DIRECTIVE_RE.finditer(
            conf_path.read_text(encoding="utf-8"),
        ),
    )
    # Регрессия: отсутствие директивы = дефолт nginx 1m, presigned-PUT
    # картинок больше мегабайта падает с 413 (бейдж "ошибка" в галерее).
    assert directive_matches, (
        f"в {conf_path} нет client_max_body_size: nginx применит "
        "дефолт 1m и будет резать загрузки с 413"
    )
    limit_bytes = 0
    for directive_match in directive_matches:
        size_text = directive_match.group(1)
        unit_suffix = directive_match.group(2)
        declared_bytes = int(size_text) * UNIT_MULTIPLIERS[unit_suffix.lower()]
        limit_bytes = max(limit_bytes, declared_bytes)
    video_limit_bytes = max(ATTACHMENT_CONTENT_TYPE_LIMITS.values())
    assert limit_bytes >= video_limit_bytes, (
        f"{conf_path}: {limit_bytes} байт меньше лимита видео-вложений "
        f"контракта ({video_limit_bytes} байт)"
    )
    purpose_limit_bytes = max(PURPOSE_LIMITS.values())
    assert limit_bytes >= purpose_limit_bytes, (
        f"{conf_path}: {limit_bytes} байт меньше лимита purpose "
        f"контракта ({purpose_limit_bytes} байт)"
    )
