"""Загрузка файлов сида в object storage.

Единственное место пакета, знающее про серверную загрузку: контекст
файлов одного рецепта и заливка обложки/вложений блоков. Фабрика
Garage-клиента - общая с di.py (GarageS3Storage.from_settings в
foodgram.infra.storage.garage); сид строит независимый клиент, а не
берёт его из DI-контейнера: контейнер кэширует один инстанс на
процесс, сиду же важен свежий (и подменяемый в тестах) инстанс.
"""

from pathlib import Path
from typing import NamedTuple, Protocol

from foodgram.seeding.reporter import SeedReporter


class SeedStorage(Protocol):
    """Минимальный storage-порт сида: только серверная загрузка.

    Узко намеренно: сиду хватает put_object, поэтому и боевой
    GarageS3Storage, и тестовый InMemoryStorage подходят структурно.
    """

    def put_object(
        self,
        *,
        key: str,
        content_type: str,
        body: bytes,
    ) -> None:
        """Кладёт объект целиком (ключ, тип содержимого, байты)."""


class SeedFilesContext(NamedTuple):
    """data-dir + storage + индекс рецепта для загрузки файлов блоков.

    Пути файлов "blocks"/attachments резолвятся относительно data-dir;
    recipe_index участвует в именовании ключей объектов в storage.
    """

    data_dir: Path
    storage: SeedStorage
    recipe_index: int


def upload_cover_photo(
    *,
    data_dir: Path,
    storage: SeedStorage,
    author_id: int,
    index: int,
    reporter: SeedReporter,
) -> str:
    """Обложка photos/{index:03d}.jpg -> recipes/{author_id}/{index:03d}.jpg.

    Файла нет - предупреждение и "" (рецепт создаётся без изображения):
    фото ведутся вне репозитория и могут отставать от recipes.json.
    """
    photo_path = data_dir / "photos" / f"{index:03d}.jpg"
    if not photo_path.exists():
        reporter.info(f"  нет фото {photo_path} — рецепт без изображения")
        return ""
    image_key = f"recipes/{author_id}/{index:03d}.jpg"
    storage.put_object(
        key=image_key,
        body=photo_path.read_bytes(),
        content_type="image/jpeg",
    )
    return image_key


def upload_seed_file(
    files_context: SeedFilesContext,
    raw_file: object,
    author_id: int,
    number: str,
    reporter: SeedReporter,
) -> str | None:
    """Файл блока (путь относительно data-dir) -> storage.

    Ключ - recipes/{author_id}/attachments/{recipe:03d}-{number}-{имя};
    файла нет или путь не указан - предупреждение и None.
    """
    file_name = str(raw_file or "")
    if not file_name:
        reporter.info(
            f"  у блока {files_context.recipe_index:03d}-{number} "
            "не указан file — пропущен"
        )
        return None
    file_path = files_context.data_dir / file_name
    if not file_path.exists():
        reporter.info(f"  нет файла вложения {file_path} — пропущен")
        return None
    object_key = (
        f"recipes/{author_id}/attachments/"
        f"{files_context.recipe_index:03d}-{number}-{file_path.name}"
    )
    files_context.storage.put_object(
        key=object_key,
        body=file_path.read_bytes(),
        content_type="image/jpeg",
    )
    return object_key
