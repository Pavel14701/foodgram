"""Модели домена «пользователи и авторизация» (историческое приложение).

User (AUTH_USER_MODEL), AuthToken и Subscription остаются в приложении
foodgram, а не в отдельном доменном приложении users, намеренно:
исторические миграции foodgram.0001/0002 содержат FK
``to=settings.AUTH_USER_MODEL``. Смена app_label пользователя сделала бы
миграции взаимоисключающими:

- с ``run_before`` (users-инициализация раньше foodgram.0001) —
  ``InconsistentMigrationHistory`` на любой уже мигрированной БД;
- без него — падение fresh-миграции (FK на users.User висит в состоянии,
  а таблицы users_user нет в момент DDL).

Пока история не слита/не пережата, этот домен живёт здесь; таблицы
``foodgram_user*`` не переименовываются. Каталог/рецепты/корзина при
этом разъехались по приложениям верхнего уровня recipes и cart (src/).
"""

import datetime as dt
import hashlib
import secrets
from typing import ClassVar, cast

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone
from dmr.internal.types import EMPTY
from dmr.security.token.constants import TOKEN_DEFAULT_EXPIRY
from dmr.security.token.token import TokenLikeSync


def hash_token(raw: str) -> str:
    """SHA-256 «сырого» ключа: в БД хранится только хэш (PQ-safe).

    Argon2 (см. pyproject) — для паролей: там медленный хэш защищает
    низкоэнтропийный секрет от брутфорса. Ключ токена — 256-бит
    secrets.token_hex, брутфорсить его SHA-256 бессмысленно, а argon2
    стоил бы ~43 мс × 2 хэша на каждый авторизованный запрос.
    """
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class UserManager(BaseUserManager["User"]):
    """Менеджер пользователей с email вместо username."""

    def create_user(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: object,
    ) -> User:
        """Создаёт пользователя с хэшем пароля."""
        if not email:
            raise ValueError("email is required")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: object,
    ) -> User:
        """Создаёт суперпользователя (is_staff + is_superuser)."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True or (
            extra_fields.get("is_superuser") is not True
        ):
            raise ValueError(
                "Superuser must have is_staff=True and is_superuser=True",
            )
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Пользователь с email-логином и аватаром в object storage.

    username/first_name/last_name/is_active/is_staff/date_joined
    наследуются от AbstractUser (username уже с UnicodeUsernameValidator —
    тот же паттерн, что в контракте).
    """

    email = models.EmailField(unique=True, max_length=254)
    avatar_key = models.CharField(max_length=100, null=True, blank=True)

    objects: ClassVar[UserManager] = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username", "first_name", "last_name"]


class AuthToken(TokenLikeSync["User"], models.Model):
    """Токен авторизации (Authorization: Token <key>)."""

    key = models.CharField(primary_key=True, max_length=64)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="tokens",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    def __str__(self) -> str:
        return self.key

    @property
    def is_expired(self) -> bool:
        """Истёк ли срок жизни токена (TTL — политика сервисного слоя)."""
        return self.expires_at <= timezone.now()

    @property
    def is_active(self) -> bool:
        """Активен, пока пользователь активен и токен не истёк."""
        return self.user.is_active and not self.is_expired

    def get_user(self) -> User:
        """Возвращает владельца токена."""
        return self.user

    def mark_used(self) -> None:
        """Foodgram не отслеживает last_used."""

    def revoke(self, *, at: dt.datetime | None = None) -> None:
        """Отзывает токен (удаляет строку)."""
        self.delete()

    @classmethod
    def issue(
        cls,
        *,
        user: AbstractUser,
        name: str,
        expires_at: dt.datetime | None | object = EMPTY,
        token_size: int | None = None,
        token_secret: str | None = None,
        token_salt: str | None = None,
        token_algorithm: str | None = None,
    ) -> tuple[AuthToken, str]:
        """Создаёт токен: сырой ключ отдаётся клиенту один раз.

        Срок жизни — политика вызывающего кода (доменная логика): явный
        expires_at сохраняется как есть, EMPTY — дефолт протокола dmr
        (TOKEN_DEFAULT_EXPIRY). token_size/secret/salt/algorithm — часть
        сигнатуры протокола TokenLikeSync; намеренно игнорируются: хэш
        ключа — бессолевой SHA-256 (см. hash_token).
        """
        # Протокол типизирует сентинел как object — сужаем на его границе
        expiry = cast("dt.datetime | EMPTY | None", expires_at)
        if expiry is None:
            msg = "Foodgram: бессрочные токены не поддерживаются"
            raise ValueError(msg)
        raw = secrets.token_hex(32)
        token = cls(
            key=hash_token(raw),
            user_id=user.pk,
            expires_at=(
                timezone.now() + TOKEN_DEFAULT_EXPIRY
                if expiry is EMPTY
                else expiry
            ),
        )
        token.save()
        return token, raw

    @classmethod
    def find_raw(
        cls,
        raw_token: str,
        *,
        token_secret: str | None = None,
        token_salt: str | None = None,
        token_algorithm: str | None = None,
    ) -> AuthToken | None:
        """Ищет по SHA-256 «сырого» ключа (в БД только хэш, PQ-safe).

        token_secret/salt/algorithm — часть сигнатуры протокола; см. issue.
        """
        return (
            cls.objects.select_related("user")
            .filter(key=hash_token(raw_token))
            .first()
        )


class Subscription(models.Model):
    """Подписка пользователя на автора."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="subscriptions_from",
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="subscriptions_to",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "author"],
                name="subscription_uq",
            ),
            models.CheckConstraint(
                condition=~models.Q(user=models.F("author")),
                name="subscription_not_self",
            ),
        ]
