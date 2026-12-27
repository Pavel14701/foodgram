"""Порт object storage (Garage S3) и реализации.

Разбивка по ответственности: ``port`` - чистый контракт (ObjectMeta +
ObjectStoragePort), ``garage`` - S3-адаптер, ``memory`` - тестовый
дубль. Здесь только реэкспорт: исторические импорты
``from foodgram.infra.storage import ...`` (di.py, management-команды,
доменная логика, ~десяток тестов) остаются рабочими.
"""

from foodgram.infra.storage.garage import GarageS3Storage
from foodgram.infra.storage.memory import InMemoryStorage
from foodgram.infra.storage.port import ObjectMeta, ObjectStoragePort

__all__ = [
    "GarageS3Storage",
    "InMemoryStorage",
    "ObjectMeta",
    "ObjectStoragePort",
]
