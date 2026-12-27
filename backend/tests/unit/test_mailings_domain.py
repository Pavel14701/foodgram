"""Юнит-тесты чистого домена mailings: политика, ссылки, отписка.

Без БД, сети и settings: числа приходят параметрами, ссылки собираются
из переданного base_url, подпись - на Django signing (SECRET_KEY из
тестового окружения). Расписание дайджеста и маскирование ошибок -
тоже чистые функции (schedule/mask).
"""

import datetime as dt

import pytest

from foodgram.infra.mailer import Letter
from mailings.domain import mask, policy, schedule
from mailings.domain.links import build_link
from mailings.domain.unsubscribe import (
    make_unsubscribe_token,
    parse_unsubscribe_token,
)

pytestmark = pytest.mark.unit

#: Фиктивный user_id для проверки подписи отписки
USER_ID = 42


class TestNextAttemptDelay:
    """Экспоненциальный бэкофф: 1, 2, 4, ... минут с капом 60."""

    def test_first_failure_delays_one_minute(self) -> None:
        assert policy.next_attempt_delay(1) == dt.timedelta(minutes=1)

    def test_second_failure_delays_two_minutes(self) -> None:
        assert policy.next_attempt_delay(2) == dt.timedelta(minutes=2)

    def test_third_failure_delays_four_minutes(self) -> None:
        assert policy.next_attempt_delay(3) == dt.timedelta(minutes=4)

    def test_delay_doubles_until_cap(self) -> None:
        assert policy.next_attempt_delay(5) == dt.timedelta(minutes=16)
        assert policy.next_attempt_delay(6) == dt.timedelta(minutes=32)

    def test_delay_is_capped_at_sixty_minutes(self) -> None:
        assert policy.next_attempt_delay(7) == dt.timedelta(minutes=60)
        assert policy.next_attempt_delay(20) == dt.timedelta(minutes=60)


class TestNextStatus:
    """Предел попыток: последняя неудача закрывает письмо failed."""

    def test_pending_while_attempts_left(self) -> None:
        assert policy.next_status(attempts=1, max_attempts=5) == "pending"
        assert policy.next_status(attempts=4, max_attempts=5) == "pending"

    def test_failed_at_max_attempts(self) -> None:
        assert policy.next_status(attempts=5, max_attempts=5) == "failed"
        assert policy.next_status(attempts=6, max_attempts=5) == "failed"


class TestRecipientAllows:
    """Допуск получателя МАССОВЫХ рассылок (не транзакционных)."""

    def test_confirmed_opted_in_active_user_receives(self) -> None:
        state = policy.RecipientState(
            email_confirmed_at=dt.datetime(2026, 1, 1, tzinfo=dt.UTC),
            mailouts_enabled=True,
            is_active=True,
        )
        assert policy.recipient_allows(state) is True

    @pytest.mark.parametrize(
        ("confirmed", "mailouts", "active"),
        [
            (None, True, True),  # email не подтверждён
            (dt.datetime(2026, 1, 1, tzinfo=dt.UTC), False, True),  # отписан
            (dt.datetime(2026, 1, 1, tzinfo=dt.UTC), True, False),  # бан
        ],
    )
    def test_denied_states(
        self,
        confirmed: dt.datetime | None,
        mailouts: bool,
        active: bool,
    ) -> None:
        state = policy.RecipientState(
            email_confirmed_at=confirmed,
            mailouts_enabled=mailouts,
            is_active=active,
        )
        assert policy.recipient_allows(state) is False


class TestBuildLink:
    """Ссылки писем: {BASE_URL}/{маршрут}?token=... (фронтовые маршруты)."""

    def test_confirm_email_route(self) -> None:
        link = build_link(
            base_url="https://food.example.com",
            kind="confirm_email",
            token="abc123",
        )
        assert link == "https://food.example.com/email-confirm?token=abc123"

    def test_reset_password_route(self) -> None:
        link = build_link(
            base_url="http://localhost:5173/",
            kind="reset_password",
            token="xyz",
        )
        assert link == (
            "http://localhost:5173/reset-password/confirm?token=xyz"
        )

    def test_unknown_kind_is_loud_error(self) -> None:
        with pytest.raises(ValueError, match="newsletter"):
            build_link(
                base_url="http://localhost",
                kind="newsletter",
                token="x",
            )


class TestUnsubscribeToken:
    """Подписанный безсрочный токен отписки (signing + соль)."""

    def test_roundtrip_returns_user_id(self) -> None:
        token = make_unsubscribe_token(USER_ID)
        assert parse_unsubscribe_token(token) == USER_ID

    def test_tampered_token_is_none(self) -> None:
        token = make_unsubscribe_token(USER_ID)
        assert parse_unsubscribe_token(token + "x") is None
        assert parse_unsubscribe_token("") is None
        assert parse_unsubscribe_token("garbage") is None

    def test_foreign_salt_token_is_none(self) -> None:
        # Подпись другой солью проекта не проходит отписку
        from django.core import signing

        foreign = signing.dumps(USER_ID, salt="another_salt")
        assert parse_unsubscribe_token(foreign) is None

    def test_non_int_payload_is_none(self) -> None:
        from django.core import signing

        forged = signing.dumps(str(USER_ID), salt="mailings_unsubscribe")
        assert parse_unsubscribe_token(forged) is None


class TestLetterUnsubscribeHeaders:
    """Заголовки List-Unsubscribe добавляются копией (Letter frozen)."""

    def test_headers_added_and_original_untouched(self) -> None:
        letter = Letter(to="a@example.com", subject="s", text="t")
        decorated = letter.with_unsubscribe(
            token="tok",
            base_url="http://localhost:5173",
        )
        assert letter.headers == {}
        assert decorated.headers["List-Unsubscribe"] == (
            "<http://localhost:5173/unsubscribe?token=tok>"
        )
        assert (
            decorated.headers["List-Unsubscribe-Post"]
            == "List-Unsubscribe=One-Click"
        )

    def test_existing_headers_preserved(self) -> None:
        letter = Letter(
            to="a@example.com",
            subject="s",
            text="t",
            headers={"X-Custom": "1"},
        )
        decorated = letter.with_unsubscribe(
            token="tok",
            base_url="http://localhost",
        )
        assert decorated.headers["X-Custom"] == "1"


class TestDigestSchedule:
    """Расписание дайджеста: границы периода и идемпотентность ключа."""

    _SCHEDULE = schedule.DigestSchedule(enabled=True, weekday=0, hour=10)

    def test_due_on_weekday_and_hour(self) -> None:
        monday_10 = dt.datetime(2026, 1, 5, 10, 0)  # понедельник
        assert schedule.is_due(self._SCHEDULE, monday_10) is True

    def test_not_due_on_other_weekday(self) -> None:
        tuesday_10 = dt.datetime(2026, 1, 6, 10, 0)
        assert schedule.is_due(self._SCHEDULE, tuesday_10) is False

    def test_not_due_in_other_hour_of_same_day(self) -> None:
        monday_9 = dt.datetime(2026, 1, 5, 9, 59)
        monday_11 = dt.datetime(2026, 1, 5, 11, 0)
        assert schedule.is_due(self._SCHEDULE, monday_9) is False
        assert schedule.is_due(self._SCHEDULE, monday_11) is False

    def test_disabled_never_due(self) -> None:
        off = schedule.DigestSchedule(enabled=False, weekday=0, hour=10)
        monday_10 = dt.datetime(2026, 1, 5, 10, 0)
        assert schedule.is_due(off, monday_10) is False

    def test_period_key_is_date_of_anchor(self) -> None:
        moment = dt.datetime(2026, 1, 5, 10, 30)
        assert schedule.period_key(moment) == "2026-01-05"

    def test_window_start_is_seven_days_back(self) -> None:
        moment = dt.datetime(2026, 1, 5, 10, 30)
        start = schedule.window_start(moment)
        assert start == dt.datetime(2025, 12, 29, 10, 30)
        assert (moment - start) == dt.timedelta(days=schedule.WINDOW_DAYS)


class TestErrorMasking:
    """Маскирование email и обрезка ошибок воркера (500 символов)."""

    def test_masks_recipient_address(self) -> None:
        noisy = (
            "SMTPRecipientsRefused: ('u@example.com', 550, b'User unknown')"
        )
        masked = mask.mask_emails(noisy)
        assert "u@example.com" not in masked
        assert mask.EMAIL_MASK in masked
        assert "SMTPRecipientsRefused" in masked

    def test_masks_all_addresses(self) -> None:
        text = "to a@b.co and cc d.e+f@host.example.org done"
        masked = mask.mask_emails(text)
        assert "@" not in masked.replace(mask.EMAIL_MASK, "")

    def test_sanitize_truncates_to_limit(self) -> None:
        text = "x" * 5000
        clipped = mask.sanitize_error(text)
        assert len(clipped) == mask.MAX_ERROR_LENGTH

    def test_sanitize_masks_before_clip(self) -> None:
        text = "failed for user@example.com " + "y" * 600
        clipped = mask.sanitize_error(text)
        assert "user@example.com" not in clipped
        assert len(clipped) <= mask.MAX_ERROR_LENGTH
