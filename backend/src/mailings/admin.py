"""Админка исходящей почты: outbox + админская рассылка (Newsletter).

Строки outbox - операционные данные (не контент): правка запрещена
(ReadOnlyAdmin из foodgram.admin), тексты писем читаются в детальной
странице. "Повторить" сбрасывает письмо в pending с нулевой задержкой
- для разбора инцидентов (SMTP лежал, письма застряли в failed).

Newsletter - контент: форма создания + action "Разослать"
(services/newsletter.py: политика получателей, идемпотентность по
sent_at, отчёт о результате в message_user).
"""

from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils import timezone

from foodgram.admin import OperatorAdminMixin, ReadOnlyAdmin
from mailings.models import Newsletter, OutboxLetter
from mailings.services import newsletter as newsletter_service


@admin.register(OutboxLetter)
class OutboxLetterAdmin(ReadOnlyAdmin):
    """Исходящие: только просмотр + action повторной постановки."""

    list_display = (
        "id",
        "kind",
        "to_email",
        "subject",
        "status",
        "attempts",
        "next_attempt_at",
        "sent_at",
        "created_at",
    )
    list_filter = ("status", "kind")
    search_fields = ("to_email", "subject")
    ordering = ("-id",)
    readonly_fields = (
        "to_email",
        "kind",
        "subject",
        "body_text",
        "body_html",
        "status",
        "attempts",
        "last_error",
        "created_at",
        "next_attempt_at",
        "sent_at",
    )

    actions = ("retry",)

    @admin.action(description="Повторить отправку (сброс в pending)")
    def retry(
        self,
        request: HttpRequest,
        queryset: QuerySet[OutboxLetter],
    ) -> None:
        """Возвращает выбранные письма в очередь (немедленная попытка)."""
        updated = queryset.update(
            status=OutboxLetter.Status.PENDING,
            next_attempt_at=timezone.now(),
            last_error="",
        )
        self.message_user(
            request,
            f"Возвращено в очередь писем: {updated}",
        )


@admin.register(Newsletter)
class NewsletterAdmin(OperatorAdminMixin, admin.ModelAdmin[Newsletter]):
    """Админская рассылка: создание + action "Разослать" (идемпотентно).

    sent_at/recipients_count заполняет только "Разослать" - в форме их
    править нельзя. Повторное действие по разосланной рассылке писем
    не ставит (guard в services.newsletter.distribute).
    """

    list_display = (
        "id",
        "subject",
        "created_at",
        "sent_at",
        "recipients_count",
    )
    search_fields = ("subject",)
    ordering = ("-id",)
    fields = (
        "subject",
        "body_text",
        "created_at",
        "sent_at",
        "recipients_count",
    )
    readonly_fields = ("created_at", "sent_at", "recipients_count")
    actions = ("distribute",)

    @admin.action(description="Разослать подписчикам")
    def distribute(
        self,
        request: HttpRequest,
        queryset: QuerySet[Newsletter],
    ) -> None:
        """Ставит письма каждой неотправленной рассылке выбора."""
        distributed = 0
        letters = 0
        already = 0
        for item in queryset:
            if item.sent_at is not None:
                already += 1
                continue
            letters += newsletter_service.distribute(item)
            distributed += 1
        self.message_user(
            request,
            "Разослано рассылок: "
            f"{distributed} (писем поставлено: {letters})"
            + (f"; уже разослано ранее: {already}" if already else ""),
        )
