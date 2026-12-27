"""Модели домена "пользователи и авторизация" (историческое приложение).

User (AUTH_USER_MODEL), AuthToken и Subscription остаются в приложении
foodgram, а не в отдельном доменном приложении users, намеренно:
исторические миграции foodgram.0001/0002 содержат FK
``to=settings.AUTH_USER_MODEL``. Смена app_label пользователя сделала бы
миграции взаимоисключающими:

- с ``run_before`` (users-инициализация раньше foodgram.0001) -
  ``InconsistentMigrationHistory`` на любой уже мигрированной БД;
- без него - падение fresh-миграции (FK на users.User висит в состоянии,
  а таблицы users_user нет в момент DDL).

Пока история не слита/не пережата, этот домен живёт здесь; таблицы
``foodgram_user*`` не переименовываются. Каталог/рецепты/корзина при
этом разъехались по приложениям верхнего уровня recipes и cart (src/).

Жизненный цикл токенов (выдача/поиск/отзыв/очистка) живёт в
repositories/tokens.py: модель AuthToken остаётся "тонкой" - поля плюс
методы протокола dmr TokenLikeSync, которые делегируют туда (сигнатуры
протокола прибиты сгенерированным auth-слоем). hash_token
реэкспортируется отсюда для foodgram/infra/auth.py: файл прибит
сгенерированным кодом и импортирует его из models.

EmailToken - одноразовые токены писем (подтверждение email, сброс
пароля): в БД только SHA-256 ключа, сырой ключ живёт один раз - в
ссылке письма. Жизненный цикл - repositories/email_tokens.py.
"""

from __future__ import annotations

import datetime as dt
from typing import ClassVar

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone
from dmr.internal.types import EMPTY
from dmr.security.token.token import TokenLikeSync

from foodgram.domain.tokens import hash_token
from foodgram.repositories.tokens import find_by_raw, issue_token

# hash_token - реэкспорт из foodgram.domain.tokens: foodgram/infra/
# auth.py прибит сгенерированным кодом и импортирует его из models;
# mypy no_implicit_reexport требует явного перечисления в __all__.
__all__ = [
    "AuthToken",
    "EmailToken",
    "Subscription",
    "User",
    "UserManager",
    "hash_token",
]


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
    наследуются от AbstractUser (username уже с UnicodeUsernameValidator -
    тот же паттерн, что в контракте).
    """

    email = models.EmailField(unique=True, max_length=254)
    avatar_key = models.CharField(max_length=100, null=True, blank=True)
    # Подтверждение email: None - ещё не подтверждён (ссылка из письма
    # не пройдена). По умолчанию активация не обязательна
    # (AUTH_EMAIL_ACTIVATION_REQUIRED=false): аккаунт активен сразу,
    # письмо - уведомление; при true is_active=False до подтверждения.
    email_confirmed_at = models.DateTimeField(null=True, blank=True)
    # Согласие на рассылки (new_recipe/newsletter/digest - следующий
    # этап); транзакционные письма (подтверждение/сброс) идут всегда.
    mailouts_enabled = models.BooleanField(default=True)

    objects: ClassVar[UserManager] = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username", "first_name", "last_name"]


class AuthToken(TokenLikeSync["User"], models.Model):
    """Токен авторизации (Authorization: Token <key>).

    Методы протокола TokenLikeSync прибиты сгенерированным auth-слоем
    (api/token_auth.py зовёт find_raw/is_active/get_user/mark_used) -
    поэтому остаются на модели и делегируют жизненный цикл в tokens.py.
    """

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
        """Истёк ли срок жизни токена (TTL - политика сервисного слоя)."""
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
        """Отзывает токен (удаляет строку); ``at`` - часть протокола."""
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
        """Создаёт токен; политика срока - вызывающий код (см. tokens).

        token_size/secret/salt/algorithm - часть сигнатуры протокола
        TokenLikeSync; foodgram их игнорирует (см.
        foodgram.repositories.tokens.issue_token).
        """
        return issue_token(cls, user=user, name=name, expires_at=expires_at)

    @classmethod
    def find_raw(
        cls,
        raw_token: str,
        *,
        token_secret: str | None = None,
        token_salt: str | None = None,
        token_algorithm: str | None = None,
    ) -> AuthToken | None:
        """Ищет по "сырому" ключу; secret/salt/algorithm - протокол."""
        return find_by_raw(cls, raw_token)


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


class EmailToken(models.Model):
    """Одноразовый токен письма: подтверждение email или сброс пароля.

    Frozen-логика AuthToken (см. repositories/tokens.py): в БД только
    SHA-256 "сырого" ключа; сырой ключ живёт один раз - в ссылке
    письма, в логах и БД его нет. Выдача/потребление/отзыв -
    repositories/email_tokens.py (consume атомарно ставит used_at,
    поэтому повторный переход по ссылке даёт "недействительная
    ссылка", а не вторую смену пароля).
    """

    KIND_CONFIRM_EMAIL = "confirm_email"
    KIND_RESET_PASSWORD = "reset_password"
    KIND_CHOICES = (
        (KIND_CONFIRM_EMAIL, "Подтверждение email"),
        (KIND_RESET_PASSWORD, "Сброс пароля"),
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="email_tokens",
    )
    kind = models.CharField(max_length=32, choices=KIND_CHOICES)
    key_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{self.kind}:{self.key_hash[:8]}"
