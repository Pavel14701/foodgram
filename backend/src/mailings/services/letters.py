"""Сборка транзакционных писем: шаблоны, ссылки, постановка в outbox.

Рендер - Django-шаблоны ``mailings/email/{kind}_{subject.txt,body.txt,
body.html}`` (контекст: name, link, ttl_hours); ссылка - фронтовый
маршрут из mailings.domain.links + "сырой" токен. Постановка в outbox -
в текущей транзакции вызывателя (enqueue_letter), поэтому письмо
появляется только при успешном commit доменного изменения.
"""

from collections.abc import Mapping

from django.conf import settings
from django.template.loader import render_to_string

from mailings.domain import links
from mailings.models import OutboxLetter
from mailings.repositories import outbox

#: kind -> TTL-настройка (минуты) - единый источник с foodgram.services:
#: токен EmailToken выпускается на тот же срок, что указан в письме
_KIND_TTL_SETTINGS: dict[str, str] = {
    OutboxLetter.Kind.CONFIRM_EMAIL: "EMAIL_CONFIRM_TTL_MINUTES",
    OutboxLetter.Kind.RESET_PASSWORD: "EMAIL_RESET_TTL_MINUTES",
}


def render_email(
    *,
    kind: str,
    context: Mapping[str, object],
) -> tuple[str, str, str]:
    """(subject, text, html) из шаблонов письма данного kind."""
    prefix = f"mailings/email/{kind}"
    subject = render_to_string(f"{prefix}_subject.txt", context).strip()
    text = render_to_string(f"{prefix}_body.txt", context)
    html = render_to_string(f"{prefix}_body.html", context)
    return subject, text, html


def _ttl_hours(kind: str) -> int:
    """Срок жизни ссылки в часах (для текста письма), минимум 1."""
    setting_name = _KIND_TTL_SETTINGS[kind]
    minutes: int = getattr(settings, setting_name)
    return max(minutes // 60, 1)


def enqueue_email(
    *,
    kind: str,
    to_email: str,
    name: str,
    token: str,
) -> None:
    """Рендерит письмо и ставит строку outbox (в транзакции вызывателя).

    kind - OutboxLetter.Kind транзакционных писем (confirm_email/
    reset_password); token - "сырой" ключ EmailToken (только в ссылку).
    """
    link = links.build_link(
        base_url=settings.BASE_URL,
        kind=kind,
        token=token,
    )
    context: dict[str, object] = {
        "name": name,
        "link": link,
        "ttl_hours": _ttl_hours(kind),
    }
    subject, text, html = render_email(kind=kind, context=context)
    outbox.enqueue_letter(
        to_email=to_email,
        kind=kind,
        subject=subject,
        body_text=text,
        body_html=html,
    )
