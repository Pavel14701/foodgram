"""Массовые рассылки: новый рецепт, админская рассылка, дайджест.

create_recipe ставит письмо каждому ДОПУСТИМОМУ подписчику автора
в той же транзакции (откат создания удаляет строки outbox). Newsletter
идемпотентна по sent_at. Дайджест идемпотентен по DigestRun и не
ставит писем без новых рецептов. Политика получателей
(recipient_allows) проверяется на живых данных: неподтверждённые,
отписавшиеся и неактивные письма не получают.
"""

import datetime as dt
from typing import Any

import pytest
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from api.generated.actor import AuthActor
from api.generated.contracts import CreateRecipeCommand
from api.generated.schemas import RecipeBlockInput, RecipeIngredientInput
from foodgram.infra.di import resolve
from foodgram.infra.ports import MassRecipient
from foodgram.infra.storage import InMemoryStorage
from foodgram.models import Subscription, User
from mailings.domain import schedule as digest_schedule
from mailings.domain import unsubscribe
from mailings.models import DigestRun, Newsletter, OutboxLetter
from mailings.services import bulk, digest, newsletter
from mailings.services.outbox import to_letter
from recipes.logic import RecipesService
from recipes.models import Ingredient, Recipe, Tag

pytestmark = pytest.mark.db

#: Окно дайджеста "протухает" ровно через 7 дней - рецепт старше
#: границы письма не попадает
OLD_RECIPE_DAYS = 8

DIGEST_RECIPES_FOR_EXTRA = 13

#: user_id получателя в тесте заголовков отписки (парсинг токена назад)
BULK_RECIPIENT_USER_ID = 42


def _confirmed_recipient(user: User) -> User:
    """Делает пользователя допустимым получателем рассылок."""
    user.email_confirmed_at = timezone.now()
    user.mailouts_enabled = True
    user.is_active = True
    user.save(update_fields=["email_confirmed_at", "mailouts_enabled"])
    return user


def _subscribe(subscriber: User, author: User) -> Subscription:
    return Subscription.objects.create(user=subscriber, author=author)


def _create_recipe_command(user: User) -> CreateRecipeCommand:
    """Команда создания с одним text-блоком и существующим ингредиентом."""
    ingredient = Ingredient.objects.create(name="Мука", measurement_unit="г")
    Tag.objects.get_or_create(name="Завтрак", slug="breakfast")
    image_key = f"recipes/{user.pk}/abcdefab-1234-1234-1234-123456789abc.png"
    return CreateRecipeCommand(
        name="Борщ",
        image_key=image_key,
        tags=["breakfast"],
        cooking_time=30,
        ingredients=[RecipeIngredientInput(id=ingredient.pk, amount=100)],
        blocks=[RecipeBlockInput(kind="text", text="Сварить борщ")],
    )


class TestNewRecipeNotifications:
    """Письма подписчикам при публикации рецепта через API-сервис."""

    def test_subscribers_get_letter_author_excluded(
        self,
        storage: InMemoryStorage,
    ) -> None:
        """Каждому подписчику - письмо; автор себе ничего не получает."""
        author = _confirmed_recipient(
            User.objects.create_user(
                email="author@example.com",
                password="x-pass-1234",
                username="author",
                first_name="Иван",
            ),
        )
        subscriber = _confirmed_recipient(
            User.objects.create_user(
                email="sub@example.com",
                password="x-pass-1234",
                username="sub",
                first_name="Анна",
            ),
        )
        _subscribe(subscriber, author)
        storage.put(
            key=(
                f"recipes/{author.pk}/abcdefab-1234-1234-1234-123456789abc.png"
            ),
            content=b"png",
            content_type="image/png",
        )
        service = resolve(RecipesService)

        service.create_recipe(
            actor=AuthActor(
                user_id=author.pk,
                token_key="tok",
                viewer_id=author.pk,
            ),
            command=_create_recipe_command(author),
        )

        letters = list(OutboxLetter.objects.all())
        assert [letter.to_email for letter in letters] == ["sub@example.com"]
        letter = letters[0]
        assert letter.kind == OutboxLetter.Kind.NEW_RECIPE
        assert letter.status == OutboxLetter.Status.PENDING
        # Автор в шапке, получатель в приветствии - данные не путаны
        assert "Иван" in letter.subject
        assert "Борщ" in letter.subject
        assert "Здравствуйте, Анна!" in letter.body_text
        assert str(author.pk) in letter.body_text  # ссылка на рецепт
        assert "unsubscribe?token=" in letter.body_text
        assert "unsubscribe?token=" in letter.body_html
        assert '<img src="' in letter.body_html  # обложка - только URL

    def test_policy_excluded_recipients_get_nothing(
        self,
        storage: InMemoryStorage,
    ) -> None:
        """Неподтверждённые/отписавшиеся/неактивные письма не получают."""
        author = _confirmed_recipient(
            User.objects.create_user(
                email="author2@example.com",
                password="x-pass-1234",
                username="author2",
                first_name="Иван",
            ),
        )
        unconfirmed = _confirmed_recipient(
            User.objects.create_user(
                email="unconf@example.com",
                password="x-pass-1234",
                username="unconf",
                first_name="Ю",
            ),
        )
        unconfirmed.email_confirmed_at = None
        unconfirmed.save(update_fields=["email_confirmed_at"])
        opted_out = _confirmed_recipient(
            User.objects.create_user(
                email="opted@example.com",
                password="x-pass-1234",
                username="opted",
                first_name="О",
            ),
        )
        opted_out.mailouts_enabled = False
        opted_out.save(update_fields=["mailouts_enabled"])
        inactive = _confirmed_recipient(
            User.objects.create_user(
                email="banned@example.com",
                password="x-pass-1234",
                username="banned",
                first_name="Б",
                is_active=False,
            ),
        )
        _subscribe(unconfirmed, author)
        _subscribe(opted_out, author)
        _subscribe(inactive, author)
        storage.put(
            key=(
                f"recipes/{author.pk}/abcdefab-1234-1234-1234-123456789abc.png"
            ),
            content=b"png",
            content_type="image/png",
        )
        service = resolve(RecipesService)

        service.create_recipe(
            actor=AuthActor(
                user_id=author.pk,
                token_key="tok",
                viewer_id=author.pk,
            ),
            command=_create_recipe_command(author),
        )

        assert OutboxLetter.objects.count() == 0

    def test_rollback_removes_letters(
        self,
        storage: InMemoryStorage,
    ) -> None:
        """Откат транзакции создания удаляет и строки outbox (атомарно)."""
        author = _confirmed_recipient(
            User.objects.create_user(
                email="author3@example.com",
                password="x-pass-1234",
                username="author3",
                first_name="Иван",
            ),
        )
        subscriber = _confirmed_recipient(
            User.objects.create_user(
                email="sub3@example.com",
                password="x-pass-1234",
                username="sub3",
                first_name="Анна",
            ),
        )
        _subscribe(subscriber, author)
        storage.put(
            key=(
                f"recipes/{author.pk}/abcdefab-1234-1234-1234-123456789abc.png"
            ),
            content=b"png",
            content_type="image/png",
        )
        service = resolve(RecipesService)

        with pytest.raises(RuntimeError), transaction.atomic():
            service.create_recipe(
                actor=AuthActor(
                    user_id=author.pk,
                    token_key="tok",
                    viewer_id=author.pk,
                ),
                command=_create_recipe_command(author),
            )
            raise RuntimeError("simulate crash after publish")

        assert Recipe.objects.count() == 0
        assert OutboxLetter.objects.count() == 0


class TestUnsubscribeHeadersSurviveOutbox:
    """Токен отписки переживает границу outbox -> заголовки письма.

    Регрессия: токен жил только в тексте футера - строка outbox его
    не хранила, воркер собирал Letter заново без List-Unsubscribe*, и
    реальные письма уходили без One-Click отписки (RFC 8058).
    """

    def test_bulk_row_has_token_and_letter_has_headers(self) -> None:
        """Строка enqueue_bulk несёт токен; to_letter - заголовки."""
        recipient = MassRecipient(
            user_id=BULK_RECIPIENT_USER_ID,
            email="bulk@example.com",
            first_name="Анна",
            email_confirmed_at=timezone.now(),
            mailouts_enabled=True,
            is_active=True,
        )

        enqueued = bulk.enqueue_bulk(
            kind=OutboxLetter.Kind.NEWSLETTER,
            context={},
            recipients=[recipient],
            subject="Встреча сообщества",
        )

        assert enqueued == 1
        row = OutboxLetter.objects.get()
        assert row.kind == OutboxLetter.Kind.NEWSLETTER
        assert row.unsubscribe_token != ""
        # Тот же персональный токен, что в футере письма, и он
        # разбирается обратно в user_id получателя
        assert f"unsubscribe?token={row.unsubscribe_token}" in row.body_text
        assert (
            unsubscribe.parse_unsubscribe_token(row.unsubscribe_token)
            == BULK_RECIPIENT_USER_ID
        )
        letter = to_letter(row)
        header = letter.headers["List-Unsubscribe"]
        assert header.startswith("<")
        assert f"/unsubscribe?token={row.unsubscribe_token}" in header
        # Ссылка заголовка ведёт на BASE_URL проекта, как и футер
        assert header.startswith(f"<{settings.BASE_URL}")
        assert letter.headers["List-Unsubscribe-Post"] == (
            "List-Unsubscribe=One-Click"
        )


class TestNewsletterDistribution:
    """Админская рассылка: постановка всем по политике, идемпотентность."""

    def test_distribute_sends_and_records(self) -> None:
        """Разослать: письма допустимым, sent_at/recipients_count."""
        allowed = _confirmed_recipient(
            User.objects.create_user(
                email="news-ok@example.com",
                password="x-pass-1234",
                username="newsok",
                first_name="Анна",
            ),
        )
        excluded = _confirmed_recipient(
            User.objects.create_user(
                email="news-off@example.com",
                password="x-pass-1234",
                username="newsoff",
                first_name="О",
            ),
        )
        excluded.mailouts_enabled = False
        excluded.save(update_fields=["mailouts_enabled"])
        item = Newsletter.objects.create(
            subject="Встреча сообщества",
            body_text="Привет!\n\nПриходите в субботу.",
        )
        now = timezone.now()

        enqueued = newsletter.distribute(item, now=now)

        assert enqueued == 1
        letters = OutboxLetter.objects.all()
        assert [letter.to_email for letter in letters] == [
            "news-ok@example.com",
        ]
        letter = letters[0]
        assert letter.kind == OutboxLetter.Kind.NEWSLETTER
        # Тема из админки, абзацы текста в теле, футер отписки
        assert letter.subject == "Встреча сообщества"
        assert "Привет!" in letter.body_text
        assert "Приходите в субботу." in letter.body_text
        assert "unsubscribe?token=" in letter.body_text
        # Абзацы - в <p> фирменного шаблона
        assert "Привет!" in letter.body_html
        assert "Приходите в субботу." in letter.body_html
        item.refresh_from_db()
        assert item.sent_at is not None
        assert item.recipients_count == 1
        assert allowed.email  # sanity: пользователь существовал

    def test_distribute_is_idempotent(self) -> None:
        """Второй запуск ничего не шлёт: sent_at уже стоит."""
        _confirmed_recipient(
            User.objects.create_user(
                email="idem@example.com",
                password="x-pass-1234",
                username="idem",
                first_name="А",
            ),
        )
        item = Newsletter.objects.create(
            subject="Тема",
            body_text="Тело",
        )
        now = timezone.now()
        first = newsletter.distribute(item, now=now)
        assert first == 1

        second = newsletter.distribute(item, now=now + dt.timedelta(hours=1))

        assert second == 0
        assert OutboxLetter.objects.count() == 1
        item.refresh_from_db()
        assert item.sent_at == now
        assert item.recipients_count == 1


class TestDigest:
    """Дайджест: окно, идемпотентность периода, "пусто - не шлём"."""

    def setup_method(self) -> None:
        self.allowed = _confirmed_recipient(
            User.objects.create_user(
                email="digest@example.com",
                password="x-pass-1234",
                username="digest",
                first_name="Д",
            ),
        )

    def test_digest_with_new_recipes(self) -> None:
        """Новые рецепты за окно -> письма, DigestRun, пункты письма."""
        now = timezone.now()
        author = User.objects.create_user(
            email="dauthor@example.com",
            password="x-pass-1234",
            username="dauthor",
            first_name="Иван",
        )
        Recipe.objects.create(
            author=author,
            name="Свежий торт",
            image_key=f"recipes/{author.pk}/a.png",
            text="Т",
            cooking_time=10,
        )

        enqueued = digest.run_digest(now=now)

        assert enqueued == 1
        letters = OutboxLetter.objects.all()
        assert [letter.to_email for letter in letters] == [
            "digest@example.com",
        ]
        assert letters[0].kind == OutboxLetter.Kind.DIGEST
        assert "Свежий торт" in letters[0].body_text
        assert "unsubscribe?token=" in letters[0].body_text
        run = DigestRun.objects.get()
        assert run.enqueued == 1
        assert run.period_key  # дата-анкер периода

    def test_digest_second_run_same_period_is_noop(self) -> None:
        """Идемпотентность периода: повторный запуск писем не ставит."""
        now = timezone.now()
        author = User.objects.create_user(
            email="dauthor2@example.com",
            password="x-pass-1234",
            username="dauthor2",
            first_name="И",
        )
        Recipe.objects.create(
            author=author,
            name="Торт",
            image_key=f"recipes/{author.pk}/b.png",
            text="Т",
            cooking_time=10,
        )
        assert digest.run_digest(now=now) == 1

        again = digest.run_digest(now=now + dt.timedelta(minutes=5))

        assert again == 0
        assert OutboxLetter.objects.count() == 1
        assert DigestRun.objects.count() == 1

    def test_digest_without_recipes_records_empty_period(self) -> None:
        """Нет новых рецептов - письма не шлются, период фиксируется."""
        enqueued = digest.run_digest(now=timezone.now())

        assert enqueued == 0
        assert OutboxLetter.objects.count() == 0
        assert DigestRun.objects.count() == 1
        assert DigestRun.objects.get().enqueued == 0

    def test_digest_window_excludes_old_recipes(self) -> None:
        """Рецепты старше 7 дней в дайджест не попадают."""
        now = timezone.now()
        author = User.objects.create_user(
            email="dauthor3@example.com",
            password="x-pass-1234",
            username="dauthor3",
            first_name="И",
        )
        stale = Recipe.objects.create(
            author=author,
            name="Старый суп",
            image_key=f"recipes/{author.pk}/c.png",
            text="Т",
            cooking_time=10,
        )
        Recipe.objects.filter(pk=stale.pk).update(
            created_at=now - dt.timedelta(days=OLD_RECIPE_DAYS),
        )

        assert digest.run_digest(now=now) == 0
        assert OutboxLetter.objects.count() == 0

    def test_digest_limits_recipes_and_counts_extra(self) -> None:
        """Максимум 12 пунктов в письме; остальные - "и ещё N"."""
        now = timezone.now()
        author = User.objects.create_user(
            email="dauthor4@example.com",
            password="x-pass-1234",
            username="dauthor4",
            first_name="И",
        )
        for seq in range(DIGEST_RECIPES_FOR_EXTRA):
            Recipe.objects.create(
                author=author,
                name=f"Рецепт {seq}",
                image_key=f"recipes/{author.pk}/{seq}.png",
                text="Т",
                cooking_time=10,
            )

        assert digest.run_digest(now=now) == 1

        letter = OutboxLetter.objects.get()
        # Окно забирает 12 свежих (Рецепт 12 ... Рецепт 1): лимит письма
        limit = digest_schedule.MAX_RECIPES
        shown = [
            seq
            for seq in range(DIGEST_RECIPES_FOR_EXTRA)
            if f"Рецепт {seq}" in letter.body_text
        ]
        # Свежие 12 в письме (Рецепт 12 ... Рецепт 1), тринадцатый - нет
        assert shown == list(
            range(DIGEST_RECIPES_FOR_EXTRA - limit, DIGEST_RECIPES_FOR_EXTRA),
        )
        assert "И ещё 1" in letter.body_text

    def test_maybe_run_digest_respects_schedule(
        self,
        settings: Any,
    ) -> None:
        """maybe_run_digest: None вне расписания; письмо - в час X."""
        now = timezone.now()
        settings.DIGEST_ENABLED = True
        settings.DIGEST_WEEKDAY = now.weekday()
        settings.DIGEST_HOUR = now.hour
        author = User.objects.create_user(
            email="dauthor5@example.com",
            password="x-pass-1234",
            username="dauthor5",
            first_name="И",
        )
        Recipe.objects.create(
            author=author,
            name="Чизкейк",
            image_key=f"recipes/{author.pk}/d.png",
            text="Т",
            cooking_time=10,
        )
        assert digest.maybe_run_digest(now=now) == 1

        settings.DIGEST_HOUR = (now.hour + 1) % 24
        settings.DIGEST_WEEKDAY = (now.weekday() + 1) % 7
        assert digest.maybe_run_digest(now=now) is None

    def test_maybe_run_digest_disabled(
        self,
        settings: Any,
    ) -> None:
        """DIGEST_ENABLED=false - расписание не наступает никогда."""
        now = timezone.now()
        settings.DIGEST_ENABLED = False
        settings.DIGEST_WEEKDAY = now.weekday()
        settings.DIGEST_HOUR = now.hour
        assert digest.maybe_run_digest(now=now) is None
