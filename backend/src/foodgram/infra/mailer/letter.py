"""Письмо как значение: адресат, тема, тексты и служебные заголовки.

Чистая структура без Django - порт Mailer (port.py) принимает её,
адаптеры (smtp.py, memory.py) собирают из неё свой транспорт. Хранить
здесь сырые одноразовые токены допустимо: Letter живёт в памяти и
outbox-строке, в логи не попадает (логируется только факт отправки).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace


@dataclass(frozen=True, slots=True)
class Letter:
    """Одно исходящее письмо (текст обязателен, html - альтернатива)."""

    to: str
    subject: str
    text: str
    html: str = ""
    headers: Mapping[str, str] = field(default_factory=dict)

    def with_unsubscribe(self, *, token: str, base_url: str) -> Letter:
        """Копия с заголовками отписки (List-Unsubscribe/...-Post).

        Только для рассылок (new_recipe/newsletter/digest - следующий
        этап); транзакционные письма (подтверждение/сброс) отписке не
        подлежат и этот метод не вызывают. Ссылка ведёт на фронтовый
        маршрут ``{BASE_URL}/unsubscribe?token=...`` - тот же токен
        (подписанное значение), что и в теле рассылки.
        """
        base = base_url.rstrip("/")
        url = f"{base}/unsubscribe?token={token}"
        return replace(
            self,
            headers={
                **self.headers,
                "List-Unsubscribe": f"<{url}>",
                "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            },
        )
