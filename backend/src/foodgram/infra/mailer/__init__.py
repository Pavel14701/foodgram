"""Порт отправки почты и адаптеры.

Разбивка по ответственности (зеркало foodgram/infra/storage):
``letter`` - письмо-значение, ``port`` - контракт Mailer,
``smtp`` - прод-адаптер поверх django.core.mail, ``memory`` -
тестовый дубль, ``headers`` - сырые значения List-Unsubscribe*
(заголовки отписки без сворачивания в encoded-words). Здесь только
реэкспорт: импорты ``from foodgram.infra.mailer import ...``
остаются краткими.
"""

from foodgram.infra.mailer.letter import Letter
from foodgram.infra.mailer.memory import MemoryMailer
from foodgram.infra.mailer.port import Mailer
from foodgram.infra.mailer.smtp import DjangoMailer

__all__ = [
    "DjangoMailer",
    "Letter",
    "Mailer",
    "MemoryMailer",
]
