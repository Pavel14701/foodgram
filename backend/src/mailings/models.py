"""Модели исходящей почты: transactional outbox и массовые рассылки.

OutboxLetter - строка письма, создаваемая В ТОЙ ЖЕ транзакции, что и
доменное изменение (регистрация, новый рецепт, рассылка, дайджест):
commit делает письмо видимым воркеру, откат - исчезающим. Воркер
(services/outbox.py, команда send_outbox) забирает готовые к отправке
строки и отдаёт их порту Mailer; рендер из шаблонов происходит при
постановке (в enqueue), воркер только отправляет сохранённые тексты.

Newsletter - админская рассылка (subject + текст); "Разослать" в
админке ставит письма и фиксирует sent_at/recipients_count
(идемпотентно). DigestRun - журнал еженедельных дайджестов: уникальный
ключ периода делает проход воркера идемпотентным.
"""

from django.db import models
from django.utils import timezone


class OutboxLetter(models.Model):
    """Одно исходящее письмо с состоянием доставки и политикой повтора."""

    class Kind(models.TextChoices):
        """Тип письма (совпадает с EmailToken.KIND_* у транзакционных)."""

        CONFIRM_EMAIL = "confirm_email", "Подтверждение email"
        RESET_PASSWORD = "reset_password", "Сброс пароля"
        NEW_RECIPE = "new_recipe", "Новый рецепт автора (следующий этап)"
        NEWSLETTER = "newsletter", "Рассылка (следующий этап)"
        DIGEST = "digest", "Дайджест (следующий этап)"

    class Status(models.TextChoices):
        """Состояние доставки."""

        PENDING = "pending", "Ожидает отправки"
        SENT = "sent", "Отправлено"
        FAILED = "failed", "Не отправлено (исчерпаны попытки)"

    to_email = models.EmailField("адрес получателя", max_length=254)
    kind = models.CharField("тип письма", max_length=32, choices=Kind.choices)
    subject = models.CharField("тема", max_length=255)
    body_text = models.TextField("текст письма")
    body_html = models.TextField("html письма", blank=True, default="")
    # Персональный подписанный токен отписки: только у массовых kinds
    # (new_recipe/newsletter/digest), у транзакционных пусто. Хранится
    # в открытом виде - то же значение уходит в ссылку футера письма,
    # в логи не попадает (логируется только факт отправки).
    unsubscribe_token = models.CharField(
        "токен отписки",
        max_length=255,
        blank=True,
        default="",
    )
    status = models.CharField(
        "статус",
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    attempts = models.PositiveIntegerField("число попыток", default=0)
    # Последняя ошибка SMTP/шаблона; пусто, если отправок ещё не было
    last_error = models.TextField("последняя ошибка", blank=True, default="")
    created_at = models.DateTimeField("дата создания", auto_now_add=True)
    # Ранняя из (created_at, now + next_attempt_delay(attempts))
    next_attempt_at = models.DateTimeField(
        "время следующей попытки", default=timezone.now
    )
    sent_at = models.DateTimeField("время отправки", null=True, blank=True)

    class Meta:
        verbose_name = "исходящее письмо"
        verbose_name_plural = "исходящие письма"
        indexes = (
            # Селектор воркера: pending, отсортированные по сроку попытки
            models.Index(
                fields=("status", "next_attempt_at"),
                name="mailings_due_idx",
            ),
        )

    def __str__(self) -> str:
        return f"{self.kind} -> {self.to_email} ({self.status})"


class Newsletter(models.Model):
    """Админская рассылка: тема и текст, разосланные всем по политике.

    Создаётся в админке; action "Разослать" ставит письмо kind=newsletter
    каждому допустимому получателю (mailings.domain.policy) и фиксирует
    sent_at/recipients_count. Повторный запуск действия до отправки не
    доходит (sent_at уже стоит) - рассылка идемпотентна. Текст простой:
    абзацы (разделённые пустой строкой) в фирменном html-шаблоне.
    """

    subject = models.CharField("тема", max_length=255)
    body_text = models.TextField("текст")
    created_at = models.DateTimeField("дата создания", auto_now_add=True)
    # null - рассылка ещё не разослана
    sent_at = models.DateTimeField("время отправки", null=True, blank=True)
    recipients_count = models.PositiveIntegerField(
        "число получателей", default=0
    )

    class Meta:
        verbose_name = "рассылка"
        verbose_name_plural = "рассылки"

    def __str__(self) -> str:
        return f"{self.subject} ({self.created_at:%Y-%m-%d})"


class DigestRun(models.Model):
    """Факт постановки еженедельного дайджеста за период.

    Уникальный ключ периода (дата-анкер в TIME_ZONE) делает проход
    идемпотентным: воркер и ручная команда send_digest --force вторую
    постановку за тот же период не делают. ``enqueued`` - число
    фактически поставленных писем (0, когда новых рецептов за окно
    не было - запись всё равно создаётся, чтобы не пересчитывать
    период на каждом проходе).
    """

    period_key = models.CharField("ключ периода", max_length=10, unique=True)
    enqueued = models.PositiveIntegerField(
        "число поставленных писем", default=0
    )
    created_at = models.DateTimeField("дата создания", auto_now_add=True)

    class Meta:
        verbose_name = "запуск дайджеста"
        verbose_name_plural = "запуски дайджеста"

    def __str__(self) -> str:
        return f"digest {self.period_key}: {self.enqueued}"
