"""Юнит-тесты жизненного цикла токенов (foodgram.repositories.tokens).

Чистая часть (hash_token/RAW_KEY_BYTES) - foodgram.domain.tokens.
Модель AuthToken делегирует в repositories issue/find_raw; сама модель
тонкая (операции в foodgram.repositories.tokens), поэтому проверяем
операции через их публичные точки входа: функции repositories.tokens
и модельные делегаты.
"""

import datetime as dt

import pytest
from django.utils import timezone

from foodgram.domain.tokens import RAW_KEY_BYTES, hash_token
from foodgram.models import AuthToken, User
from foodgram.repositories.tokens import (
    find_by_raw,
    issue_token,
    purge_expired,
    revoke_by_key,
)

pytestmark = pytest.mark.db

SHA256_HEX_LENGTH = 64


def test_hash_token_is_deterministic_sha256() -> None:
    """hash_token: детерминированный SHA-256, 64 hex-символа."""
    digest = hash_token("raw-key")
    repeated = hash_token("raw-key")
    assert digest == repeated
    assert len(digest) == SHA256_HEX_LENGTH
    assert digest != hash_token("other-key")


def test_issue_token_stores_hash_and_returns_raw_once(user: User) -> None:
    """В БД - хэш сырого ключа; сырой ключ находит токен повторно."""
    token, raw = issue_token(AuthToken, user=user, name="unit")
    assert len(raw) == RAW_KEY_BYTES * 2
    assert token.key == hash_token(raw)
    assert token.pk is not None
    found = find_by_raw(AuthToken, raw)
    assert found is not None
    assert found.pk == token.pk


def test_issue_token_rejects_perpetual(user: User) -> None:
    """Бессрочные токены (expires_at=None) запрещены контрактом."""
    try:
        issue_token(AuthToken, user=user, name="perpetual", expires_at=None)
    except ValueError as err:
        assert "бессрочные" in str(err)
    else:
        raise AssertionError("expires_at=None должен запрещаться")


def test_revoke_by_key_deletes_only_that_token(user: User) -> None:
    """revoke_by_key удаляет строку по хэшу ключа, соседние живы."""
    token, raw = issue_token(AuthToken, user=user, name="victim")
    _, other_raw = issue_token(AuthToken, user=user, name="other")

    revoke_by_key(AuthToken, key=token.key)

    assert find_by_raw(AuthToken, raw) is None
    assert find_by_raw(AuthToken, other_raw) is not None


def test_purge_expired_keeps_live_tokens(user: User) -> None:
    """purge_expired удаляет только истёкшие токены пользователя."""
    _, live_raw = issue_token(AuthToken, user=user, name="live")
    dead, _ = issue_token(AuthToken, user=user, name="dead")
    AuthToken.objects.filter(pk=dead.pk).update(
        expires_at=timezone.now() - dt.timedelta(days=1),
    )

    purge_expired(AuthToken, user_id=user.pk)

    assert find_by_raw(AuthToken, live_raw) is not None
    assert not AuthToken.objects.filter(pk=dead.pk).exists()
