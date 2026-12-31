"""Сырые значения заголовков, которым запрещено сворачивание.

Python email при сериализации кладёт строковое значение заголовка
через ``email/policy.py::EmailPolicy._fold``: строка, для которой
``имя + значение`` не влезает в 78 символов (``max_line_length``),
повторно сворачивается - значение прогоняется через header_factory
(для ``List-Unsubscribe`` это ``UnstructuredHeader`` из
``email/headerregistry.py``) и уходит encoded-words'ами RFC 2047
(``email/_header_value_parser.py::_fold_as_ew``):
``List-Unsubscribe: =?utf-8?q?=3Chttps=3A//...?=``. Внутри URL
пробелов нет - "складывать по пробелам" нечего, токен рвётся на
куски; Gmail/Яндекс читают ``List-Unsubscribe`` как структурированный
заголовок буквально и кнопку "Отписаться" (RFC 8058 One-Click) по
такому значению не показывают. RFC 5322 разрешает строку заголовка
до 998 символов - заголовок обязан уйти одной сырой ASCII-строкой.

Механизм (проверено на Python 3.15 + Django 6.1): значение -
str-подкласс с атрибутом ``name`` и методом ``fold(policy)``. Такой
объект проходит всю цепочку отправки без изменений:

- ``django/utils/encoding.py::force_str`` возвращает str-подкласс как
  есть (первая проверка ``issubclass(type(s), str)``), поэтому
  ``EmailMessage.message()`` (django/core/mail/message.py) кладёт его
  в MIME объект как есть, не ``str()``;
- ``email/policy.py::EmailPolicy.header_store_parse`` сохраняет
  значение с совпадающим ``name`` дословно, без header_factory и без
  его валидаций;
- ``email/policy.py::EmailPolicy._fold`` зовёт ``value.fold(policy)``
  - наш ``fold`` возвращает строку "Имя: значение" + linesep политики,
  и Generator/BytesGenerator пишут её как есть (политика default у
  locmem/console/``message()``, SMTP c CRLF - у smtp-бэкенда).

Защита от header-injection остаётся: значение проверяется при
создании - только ASCII без CR/LF, иначе ``ValueError`` до отправки
(перевод строки - второй заголовок; не-ASCII упало бы при
сериализации в ASCII с непонятной ошибкой). Второй уровень защиты -
``Generator._write_headers`` с ``verify_generated_headers``
(``HeaderWriteError`` на newline в свёрнутой строке).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final, Protocol

RAW_HEADER_NAMES: Final[frozenset[str]] = frozenset(
    {
        "list-unsubscribe",
        "list-unsubscribe-post",
    },
)
"""Заголовки отписки: обязаны уходить одной сырой строкой."""


class _FoldPolicy(Protocol):
    """Минимальный контракт политики сериализации email (linesep)."""

    linesep: str


class RawHeader(str):
    """Значение заголовка, не сворачиваемое при сериализации MIME.

    Хранит имя заголовка (``name``) - по нему email.policy узнаёт
    "свой" объект и зовёт ``fold(policy)`` вместо повторного
    сворачивания (механизм - в докстринге модуля). Само значение -
    обычная строка: ``getitem``/``extra_headers``-проверки работают
    как с ``str``.
    """

    name: str

    def __new__(cls, name: str, value: str) -> RawHeader:
        if "\n" in value or "\r" in value:
            raise ValueError(
                "Header values can't contain newlines "
                f"(got {value!r} for header {name!r})",
            )
        try:
            value.encode("ascii")
        except UnicodeEncodeError:
            raise ValueError(
                "Header values must be ascii "
                f"(got {value!r} for header {name!r})",
            ) from None
        header = super().__new__(cls, value)
        header.name = name
        return header

    def __reduce__(self) -> tuple[type[RawHeader], tuple[str, str]]:
        # locmem-транспорт копирует письма deepcopy'ем: str-подкласс не
        # атомарен, восстановление идёт через reduce - отдаём наш
        # __new__(name, value), чтобы копия снова прошла валидацию и
        # получила атрибут name
        return (RawHeader, (self.name, str(self)))

    def fold(self, policy: _FoldPolicy) -> str:
        """Одна сырая строка "Имя: значение" с linesep политики."""
        value = str(self)
        return f"{self.name}: {value}{policy.linesep}"


def raw_header_values(headers: Mapping[str, str]) -> dict[str, str]:
    """Копия заголовков с сырыми значениями у List-Unsubscribe*.

    Остальные заголовки не трогаются: их сворачивание Python'ом
    корректно (текстовые значения рвутся по пробелам).
    """
    return {
        name: RawHeader(name, value)
        if name.lower() in RAW_HEADER_NAMES
        else value
        for name, value in headers.items()
    }
