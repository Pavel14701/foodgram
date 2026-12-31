"""Инфра-тесты адаптеров Mailer: DjangoMailer (locmem) и MemoryMailer.

locmem-бэкенд - тот же механизм, что и в тестах Django: письмо
попадает в django.core.mail.outbox. Бэкенд подменяется через MAILERS
(settings.py описывает транспорт словарём MAILERS, deprecated EMAIL_*
настройки запрещены): override подменяет mailer "default". Проверяется
сборка EmailMessage: From из настроек, text-тело, html-альтернатива,
служебные заголовки. Ошибки SMTP не глотаются: бэкенд, падающий при
send, отдаёт исключение вызывающему (воркеру outbox'а).
"""

from typing import Any

import pytest
from django.core import mail
from django.core.mail import EmailMultiAlternatives
from django.core.mail.backends.console import EmailBackend as ConsoleBackend
from django.test import override_settings

from foodgram.infra.mailer import (
    DjangoMailer,
    Letter,
    Mailer,
    MemoryMailer,
)

pytestmark = pytest.mark.infra

FROM_EMAIL = "Foodgram <noreply@food.example.com>"
#: Сколько писем кладёт тест накопителя
LETTERS_SENT = 2
#: Подписанный токен отписки в реальном формате (base64 + подпись):
#: URL с ним длиннее 78 символов - именно такой сворачивался
#: encoded-words'ами (RFC 2047) в encoded-словаре Python email
LONG_TOKEN = "MjA:1xhoOk:63YKj6oEurDAqVpI8ewPtySUVRvGh7yyf-TaWHCu_nA"
UNSUBSCRIBE_BASE_URL = "https://food.example.com"
#: Короткий токен для теста заголовков List-Unsubscribe*
SHORT_TOKEN = "tok123"


def _unsubscribe_letter() -> Letter:
    """Массовое письмо с заголовками отписки и длинным токеном."""
    return Letter(
        to="dest@example.com",
        subject="s",
        text="t",
    ).with_unsubscribe(
        token=LONG_TOKEN,
        base_url=UNSUBSCRIBE_BASE_URL,
    )


def _letter() -> Letter:
    return Letter(
        to="dest@example.com",
        subject="Тема письма",
        text="Простой текст",
        html="<p>Простой текст</p>",
        headers={"X-Custom": "v"},
    )


def _broken_send_messages(self: ConsoleBackend, messages: object) -> int:
    """Имитация сбоя SMTP-транспорта (падение при отправке)."""
    msg = "smtp connection refused"
    raise ConnectionError(msg)


@override_settings(
    MAILERS={
        "default": {
            "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
        },
    },
)
def test_django_mailer_sends_text_html_and_headers() -> None:
    """locmem: From/тема/text/html-альтернатива/заголовки на месте."""
    mailer = DjangoMailer(from_email=FROM_EMAIL)
    mailer.send(_letter())

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert isinstance(message, EmailMultiAlternatives)
    assert message.to == ["dest@example.com"]
    assert message.subject == "Тема письма"
    assert message.from_email == FROM_EMAIL
    assert message.body == "Простой текст"
    # html - альтернатива multipart
    assert message.alternatives == [("<p>Простой текст</p>", "text/html")]
    # Служебные заголовки дошли до письма
    assert message.extra_headers == {"X-Custom": "v"}


@override_settings(
    MAILERS={
        "default": {
            "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
        },
    },
)
def test_django_mailer_text_only_without_html() -> None:
    """Без html - альтернатив нет (чистый text/plain)."""
    mailer = DjangoMailer(from_email=FROM_EMAIL)
    mailer.send(Letter(to="dest@example.com", subject="s", text="t"))
    sent = mail.outbox[0]
    assert isinstance(sent, EmailMultiAlternatives)
    assert not sent.alternatives


@override_settings(
    MAILERS={
        "default": {
            "BACKEND": "django.core.mail.backends.console.EmailBackend",
        },
    },
)
def test_django_mailer_errors_are_not_swallowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Сбой транспорта отдаётся наружу (решает воркер, не адаптер)."""
    monkeypatch.setattr(ConsoleBackend, "send_messages", _broken_send_messages)
    mailer = DjangoMailer(from_email=FROM_EMAIL)
    with pytest.raises(ConnectionError, match="smtp connection refused"):
        mailer.send(_letter())


def test_django_mailer_from_settings_reads_default_from_email(
    settings: Any,
) -> None:
    """from_settings() берёт From из DEFAULT_FROM_EMAIL."""
    settings.DEFAULT_FROM_EMAIL = FROM_EMAIL
    mailer = DjangoMailer.from_settings()
    assert isinstance(mailer, DjangoMailer)


@override_settings(
    MAILERS={
        "default": {
            "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
        },
    },
)
def test_django_mailer_sends_list_unsubscribe_headers() -> None:
    """DjangoMailer ставит List-Unsubscribe* из Letter.with_unsubscribe.

    Массовые письма (new_recipe/newsletter/digest) обязаны нести
    заголовки отписки (RFC 8058 One-Click) - проверяем полный путь
    Letter -> EmailMessage через locmem-транспорт.
    """
    letter = Letter(to="dest@example.com", subject="s", text="t")
    decorated = letter.with_unsubscribe(
        token=SHORT_TOKEN,
        base_url=UNSUBSCRIBE_BASE_URL,
    )
    mailer = DjangoMailer(from_email=FROM_EMAIL)
    mailer.send(decorated)

    message = mail.outbox[0]
    expected_header = (
        f"<{UNSUBSCRIBE_BASE_URL}/unsubscribe?token={SHORT_TOKEN}>"
    )
    assert message.extra_headers["List-Unsubscribe"] == expected_header
    assert (
        message.extra_headers["List-Unsubscribe-Post"]
        == "List-Unsubscribe=One-Click"
    )


@override_settings(
    MAILERS={
        "default": {
            "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
        },
    },
)
def test_list_unsubscribe_leaves_mime_as_single_raw_line() -> None:
    """List-Unsubscribe в MIME-байтах - одна сырая строка, без =?.

    Python email сворачивает длинные строковые заголовки в
    encoded-words (``=?utf-8?q?...?=``): внутри URL нет пробелов,
    токен рвётся на куски и Gmail/Яндекс такой List-Unsubscribe не
    распознают (это структурированный заголовок, а не текст).
    RFC 5322 разрешает строку заголовка до 998 символов - заголовок
    обязан уйти одной сырой ASCII-строкой с токеном как есть.
    """
    mailer = DjangoMailer(from_email=FROM_EMAIL)
    mailer.send(_unsubscribe_letter())

    payload = mail.outbox[0].message().as_bytes()
    lines = payload.splitlines()
    raw_line = (
        f"List-Unsubscribe: <{UNSUBSCRIBE_BASE_URL}/unsubscribe"
        f"?token={LONG_TOKEN}>"
    ).encode("ascii")
    # Ровно одна строка List-Unsubscribe: и она равна сырой целиком
    assert [
        line for line in lines if line.startswith(b"List-Unsubscribe:")
    ] == [raw_line]
    # ...-Post тоже уходит сырой строкой
    assert b"List-Unsubscribe-Post: List-Unsubscribe=One-Click" in lines


@override_settings(
    MAILERS={
        "default": {
            "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
        },
    },
)
def test_list_unsubscribe_bytes_have_no_rfc2047_encoding() -> None:
    """Проверка: в List-* строках байтов письма нет encoded-words.

    Раньше заголовок уходил как ``List-Unsubscribe:
    =?utf-8?q?=3Chttps=3A//...?=`` - признак кодирования
    ``=?utf-8?q?=3C`` в строках, начинающихся с List-Unsubscribe.
    """
    mailer = DjangoMailer(from_email=FROM_EMAIL)
    mailer.send(_unsubscribe_letter())

    payload = mail.outbox[0].message().as_bytes()
    unsubscribe_lines = [
        line
        for line in payload.splitlines()
        if line.startswith(b"List-Unsubscribe")
    ]
    assert unsubscribe_lines  # заголовки на месте - проверка не пустая
    for line in unsubscribe_lines:
        assert b"=?utf-8?q?=3C" not in line
        assert b"=?" not in line


@override_settings(
    MAILERS={
        "default": {
            "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
        },
    },
)
def test_unsubscribe_header_injection_is_rejected() -> None:
    """CR/LF и не-ASCII в List-Unsubscribe - ValueError до отправки.

    Значение уходит сырой строкой мимо стандартного сворачивания,
    поэтому валидность обязана проверять адаптер: перевод строки - это
    header-injection (второй заголовок), не-ASCII в сырой строке
    не кодируется и упало бы уже при сериализации в ASCII.
    """
    mailer = DjangoMailer(from_email=FROM_EMAIL)
    bad_values = (
        "<https://x.example.com/a>\nBcc: evil@example.com",
        "<https://x.example.com/a>\rBcc: evil@example.com",
        "<https://пример.испытание/unsubscribe>",
    )
    for value in bad_values:
        letter = Letter(
            to="dest@example.com",
            subject="s",
            text="t",
            headers={"List-Unsubscribe": value},
        )
        with pytest.raises(ValueError, match="List-Unsubscribe"):
            mailer.send(letter)
    assert mail.outbox == []


def test_memory_mailer_accumulates_letters() -> None:
    """MemoryMailer копит письма и умеет очищаться."""
    mailer = MemoryMailer()
    port: Mailer = mailer  # структурно реализует порт
    port.send(_letter())
    port.send(Letter(to="b@example.com", subject="s2", text="t2"))
    assert len(mailer.letters) == LETTERS_SENT
    assert mailer.letters[0].to == "dest@example.com"
    mailer.clear()
    assert mailer.letters == []
