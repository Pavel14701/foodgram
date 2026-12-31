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
методы issue/find_raw/revoke, которые делегируют туда. hash_token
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
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.utils import timezone

from foodgram.domain.tokens import UNSET, hash_token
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

    Наследуемые поля AbstractUser (username, имена, флаги)
    переобъявлены с русскими verbose_name - параметры (тип, лимиты,
    default, unique) скопированы с исходных один в один, меняются
    только имена и help_text. Исключение - M2M-поля прав
    (groups/user_permissions): их не трогаем, в админке их подписывает
    перевод самого Django. username уже с UnicodeUsernameValidator -
    тот же паттерн, что в контракте.
    """

    username = models.CharField(
        "имя пользователя",
        max_length=150,
        unique=True,
        help_text=(
            "Обязательное поле. Не более 150 символов. "
            "Только буквы, цифры и символы @/./+/-/_."
        ),
        validators=(UnicodeUsernameValidator(),),
        error_messages={
            "unique": "Пользователь с таким именем уже существует.",
        },
    )
    first_name = models.CharField("имя", max_length=150, blank=True)
    last_name = models.CharField("фамилия", max_length=150, blank=True)
    password = models.CharField("пароль", max_length=128)
    last_login = models.DateTimeField(
        "последний вход",
        blank=True,
        null=True,
    )
    is_staff = models.BooleanField(
        "сотрудник",
        default=False,
        help_text="Определяет, может ли пользователь входить в админку.",
    )
    is_active = models.BooleanField(
        "активен",
        default=True,
        help_text=(
            "Определяет, считается ли пользователь активным. "
            "Снимите флаг вместо удаления учётной записи."
        ),
    )
    is_superuser = models.BooleanField(
        "статус суперпользователя",
        default=False,
        help_text=(
            "Определяет, что пользователь получает все права "
            "без явного назначения."
        ),
    )
    date_joined = models.DateTimeField(
        "дата регистрации", default=timezone.now
    )
    email = models.EmailField(
        "адрес электронной почты", unique=True, max_length=254
    )
    avatar_key = models.CharField(
        "ключ аватара в хранилище",
        max_length=100,
        null=True,
        blank=True,
    )
    # Подтверждение email: None - ещё не подтверждён (ссылка из письма
    # не пройдена). По умолчанию активация не обязательна
    # (AUTH_EMAIL_ACTIVATION_REQUIRED=false): аккаунт активен сразу,
    # письмо - уведомление; при true is_active=False до подтверждения.
    email_confirmed_at = models.DateTimeField(
        "email подтверждён",
        null=True,
        blank=True,
    )
    # Согласие на рассылки (new_recipe/newsletter/digest - следующий
    # этап); транзакционные письма (подтверждение/сброс) идут всегда.
    mailouts_enabled = models.BooleanField(
        "согласие на рассылки", default=True
    )

    objects: ClassVar[UserManager] = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username", "first_name", "last_name"]

    class Meta(AbstractUser.Meta):
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"

    def __str__(self) -> str:
        return self.get_username()


class AuthToken(models.Model):
    """Токен авторизации (Authorization: Token <key>).

    Методы issue/find_raw/get_user/mark_used/revoke остаются на модели:
    их зовут сгенерированный auth-слой (api/token_auth.py - find_raw,
    is_active, get_user, mark_used) и сервисы, жизненный цикл
    делегирован в tokens.py.
    """

    key = models.CharField("ключ", primary_key=True, max_length=64)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="tokens",
        verbose_name="пользователь",
    )
    created_at = models.DateTimeField("дата создания", auto_now_add=True)
    expires_at = models.DateTimeField("срок действия")

    class Meta:
        verbose_name = "токен авторизации"
        verbose_name_plural = "токены авторизации"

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
        """Отзывает токен (удаляет строку); ``at`` - прежняя сигнатура."""
        self.delete()

    @classmethod
    def issue(
        cls,
        *,
        user: AbstractUser,
        name: str,
        expires_at: dt.datetime | None | object = UNSET,
        token_size: int | None = None,
        token_secret: str | None = None,
        token_salt: str | None = None,
        token_algorithm: str | None = None,
    ) -> tuple[AuthToken, str]:
        """Создаёт токен; политика срока - вызывающий код (см. tokens).

        token_size/secret/salt/algorithm - наследие прежней сигнатуры;
        foodgram их игнорирует (см.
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
        """Ищет по "сырому" ключу; secret/salt/algorithm - наследие."""
        return find_by_raw(cls, raw_token)


class Subscription(models.Model):
    """Подписка пользователя на автора."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="subscriptions_from",
        verbose_name="подписчик",
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="subscriptions_to",
        verbose_name="автор",
    )
    created_at = models.DateTimeField("дата создания", auto_now_add=True)

    class Meta:
        verbose_name = "подписка"
        verbose_name_plural = "подписки"
        constraints = (
            models.UniqueConstraint(
                fields=("user", "author"),
                name="subscription_uq",
            ),
            models.CheckConstraint(
                condition=~models.Q(user=models.F("author")),
                name="subscription_not_self",
            ),
        )

    def __str__(self) -> str:
        return f"{self.user} подписан на {self.author}"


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
        verbose_name="пользователь",
    )
    kind = models.CharField("тип письма", max_length=32, choices=KIND_CHOICES)
    key_hash = models.CharField("хэш ключа", max_length=64, unique=True)
    expires_at = models.DateTimeField("срок действия")
    used_at = models.DateTimeField(
        "время использования", null=True, blank=True
    )

    class Meta:
        verbose_name = "токен письма"
        verbose_name_plural = "токены писем"

    def __str__(self) -> str:
        return f"{self.kind}:{self.key_hash[:8]}"
