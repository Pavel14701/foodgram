"""Доменная логика «пользователи и авторизация» (корневое приложение).

AuthUsersService: логин/регистрация/профили/пароли/аватары + подписки
(модель Subscription живёт здесь же — foodgram.models, см. models.py
почему домен users не переезжает). Слой services/ расформирован:
доменная логика живёт внутри своего приложения (``logic.py``), без
прослойки.

Recipe здесь — только чтение чужой модели для DTO подписок
(RecipeShortOut); импорт моделей между приложениями — штатный Django,
импорт СЕРВИСОВ чужого приложения запрещён.
"""

import datetime as dt
import hashlib
from http import HTTPStatus

import structlog
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.db import IntegrityError, models, transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone
from dmr.pagination import Page, Paginated

from api import throttle
from api.errors import (
    AlreadyExists,
    DomainError,
    ImageKeyForbidden,
    ImageKeyNotFound,
    NotFound,
    SelfAction,
)
from api.generated.actor import AnonActor, AuthActor
from api.generated.contracts import (
    ChangePasswordCommand,
    GetUserCommand,
    ListSubscriptionsCommand,
    ListUsersCommand,
    LoginCommand,
    RegisterUserCommand,
    ResetPasswordCommand,
    SubscribeCommand,
    UnsubscribeCommand,
    UpdateAvatarCommand,
)
from api.generated.schemas import (
    RecipeShortOut,
    TokenLoginOut,
    UserPrivateOut,
    UserPublicOut,
    UserWithRecipesPublicOut,
)
from foodgram.infra.storage import ObjectStoragePort
from foodgram.models import AuthToken, Subscription, User
from recipes.models import Recipe

logger = structlog.get_logger(__name__)


def _email_tag(email: str) -> str:
    """Стабильный не-PII тег email для логов (sha256, 16 hex-символов)."""
    return hashlib.sha256(email.encode("utf-8")).hexdigest()[:16]


class AuthUsersService:
    """Логин/регистрация/профили/пароли/аватары/подписки."""

    def __init__(self, storage: ObjectStoragePort) -> None:
        self._storage = storage

    # --- auth -----------------------------------------------------------

    def login(self, *, command: LoginCommand) -> TokenLoginOut:
        """Логин по email+паролю; создаёт новый токен.

        Anti-bruteforce: счётчик неуспешных попыток на email
        (AUTH_THROTTLE_LOGIN_FAILED_*); успешный вход сбрасывает счётчик.
        """
        tag = _email_tag(command.email)
        failed = throttle.window_count_peek(
            "login-failed",
            tag,
        )
        if failed >= settings.AUTH_THROTTLE_LOGIN_FAILED_LIMIT:
            raise DomainError(
                "too many failed login attempts, try again later",
                status=HTTPStatus.TOO_MANY_REQUESTS,
            )
        # Логин принимается и по email, и по username: форма входа
        # единственная, а USERNAME_FIELD модели — email.
        user = User.objects.filter(
            models.Q(email=command.email) | models.Q(username=command.email),
        ).first()
        if (
            user is None
            or not user.is_active
            or not user.check_password(command.password)
        ):
            reason = (
                "no_user"
                if user is None
                else "inactive"
                if not user.is_active
                else "bad_password"
            )
            throttle.window_count(
                "login-failed",
                tag,
                window_seconds=settings.AUTH_THROTTLE_LOGIN_FAILED_WINDOW,
            )
            logger.warning(
                "login_failed",
                email_hash=tag,
                reason=reason,
                failed_attempts=failed + 1,
            )
            raise DomainError(
                "No active account found with the given credentials",
                status=HTTPStatus.UNAUTHORIZED,
            )
        throttle.window_reset("login-failed", tag)
        _, raw = AuthToken.issue(
            user=user,
            name="login",
            expires_at=timezone.now()
            + dt.timedelta(days=settings.AUTH_TOKEN_TTL_DAYS),
        )
        # Попутно удаляем истёкшие токены этого пользователя
        AuthToken.objects.filter(
            user=user,
            expires_at__lt=timezone.now(),
        ).delete()
        logger.info("login_success", user_id=user.pk)
        return TokenLoginOut(auth_token=raw)

    def logout(self, *, actor: AuthActor) -> None:
        """Удаляет только текущий токен (остальные остаются активны)."""
        AuthToken.objects.filter(key=actor.token_key).delete()

    def register_user(self, *, command: RegisterUserCommand) -> UserPrivateOut:
        """Регистрация: уникальные email/username, валидный email.

        Anti-spam: окно попыток на email (AUTH_THROTTLE_REGISTER_*),
        считаются все попытки, включая успешные.
        """
        throttle.enforce_window(
            "register",
            _email_tag(command.email),
            limit=settings.AUTH_THROTTLE_REGISTER_LIMIT,
            window_seconds=settings.AUTH_THROTTLE_REGISTER_WINDOW,
        )
        try:
            validate_email(command.email)
        except ValidationError as err:
            raise DomainError(
                "; ".join(err.messages),
                loc=["email"],
                status=HTTPStatus.BAD_REQUEST,
            ) from err
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=command.email,
                    password=command.password,
                    username=command.username,
                    first_name=command.first_name,
                    last_name=command.last_name,
                )
        except IntegrityError as err:
            raise self._integrity_domain_error(err) from err
        return self._private_out(user)

    def get_current_user(self, *, actor: AuthActor) -> UserPrivateOut:
        """/me — собственный профиль."""
        user = self._require_user(actor.user_id)
        return self._private_out(user)

    def change_password(
        self, *, actor: AuthActor, command: ChangePasswordCommand
    ) -> None:
        """Смена пароля с проверкой текущего."""
        user = self._require_user(actor.user_id)
        if not user.check_password(command.current_password):
            raise DomainError(
                "wrong current password",
                loc=["current_password"],
                status=HTTPStatus.BAD_REQUEST,
            )
        user.set_password(command.new_password)
        user.save(update_fields=["password"])

    def reset_password(self, *, command: ResetPasswordCommand) -> None:
        """No-op: письмо не отправляется (в проекте нет SMTP).

        Anti-bruteforce: окно попыток на email (AUTH_THROTTLE_RESET_*).
        """
        throttle.enforce_window(
            "reset",
            _email_tag(command.email),
            limit=settings.AUTH_THROTTLE_RESET_LIMIT,
            window_seconds=settings.AUTH_THROTTLE_RESET_WINDOW,
        )

    # --- users ----------------------------------------------------------

    def list_users(
        self, *, actor: AuthActor, command: ListUsersCommand
    ) -> Paginated[UserPublicOut]:
        """Список пользователей (требует авторизацию)."""
        queryset = User.objects.order_by("id").annotate(
            subs=Exists(
                Subscription.objects.filter(
                    user_id=actor.user_id,
                    author=OuterRef("pk"),
                ),
            ),
        )
        paginator = Paginator(queryset, command.limit)
        page_obj = paginator.get_page(command.page)
        items = [
            self._user_public(
                user,
                is_subscribed=bool(getattr(user, "subs", False)),
            )
            for user in page_obj.object_list
        ]
        return Paginated(
            count=paginator.count,
            num_pages=paginator.num_pages,
            per_page=paginator.per_page,
            page=Page(number=page_obj.number, object_list=items),
        )

    def get_user(
        self, *, actor: AnonActor, command: GetUserCommand
    ) -> UserPublicOut:
        """Публичный профиль; 404 если нет."""
        user = User.objects.filter(id=command.user_id).first()
        if user is None:
            raise NotFound("user not found")
        return self._user_public(
            user,
            is_subscribed=self._is_subscribed(actor.viewer_id, user.pk),
        )

    def update_avatar(
        self, *, actor: AuthActor, command: UpdateAvatarCommand
    ) -> UserPrivateOut:
        """PUT аватара: префикс + HeadObject, старый объект — орфан."""
        user = self._require_user(actor.user_id)
        self._check_image_key(user, command.avatar_key, "avatars")
        if self._storage.head_object(key=command.avatar_key) is None:
            raise ImageKeyNotFound("avatar_key")
        user.avatar_key = command.avatar_key
        user.save(update_fields=["avatar_key"])
        return self._private_out(user)

    def delete_avatar(self, *, actor: AuthActor) -> None:
        """Сбрасывает avatar_key; объект из storage удаляем после коммита."""
        user = self._require_user(actor.user_id)
        old_key = user.avatar_key
        user.avatar_key = None
        user.save(update_fields=["avatar_key"])
        if old_key:
            transaction.on_commit(lambda: self._safe_delete(old_key))

    # --- subscriptions ------------------------------------------------------

    def list_subscriptions(
        self, *, actor: AuthActor, command: ListSubscriptionsCommand
    ) -> Paginated[UserWithRecipesPublicOut]:
        """Авторы, на которых подписан пользователь."""
        author_ids = Subscription.objects.filter(
            user_id=actor.user_id,
        ).values_list("author_id", flat=True)
        queryset = User.objects.filter(id__in=list(author_ids)).order_by("id")
        paginator = Paginator(queryset, command.limit)
        page_obj = paginator.get_page(command.page)
        items = [
            self._subscription_out(
                author,
                command.recipes_limit,
            )
            for author in page_obj.object_list
        ]
        return Paginated(
            count=paginator.count,
            num_pages=paginator.num_pages,
            per_page=paginator.per_page,
            page=Page(number=page_obj.number, object_list=items),
        )

    def subscribe(
        self, *, actor: AuthActor, command: SubscribeCommand
    ) -> UserWithRecipesPublicOut:
        """Подписка; на себя/повторно → 400; автора нет → 404."""
        if command.user_id == actor.user_id:
            raise SelfAction("you cannot subscribe to yourself")
        author = User.objects.filter(id=command.user_id).first()
        if author is None:
            raise NotFound("author not found")
        try:
            with transaction.atomic():
                Subscription.objects.create(
                    user_id=actor.user_id,
                    author_id=command.user_id,
                )
                out = self._subscription_out(
                    author,
                    command.recipes_limit,
                )
        except IntegrityError as err:
            raise AlreadyExists("already subscribed") from err
        return out

    def unsubscribe(
        self, *, actor: AuthActor, command: UnsubscribeCommand
    ) -> None:
        """Отписка; автора нет → 404; не был подписан → 400."""
        if not User.objects.filter(id=command.user_id).exists():
            raise NotFound("author not found")
        deleted, _ = Subscription.objects.filter(
            user_id=actor.user_id,
            author_id=command.user_id,
        ).delete()
        if deleted == 0:
            raise DomainError(
                "you are not subscribed to this author",
                status=400,
            )

    # --- helpers --------------------------------------------------------

    def _require_user(self, user_id: int) -> User:
        """Загружает активного пользователя; 401 если нет."""
        user = User.objects.filter(id=user_id).first()
        if user is None or not user.is_active:
            raise DomainError(
                "user is not active",
                status=HTTPStatus.UNAUTHORIZED,
            )
        return user

    def _safe_delete(self, key: str) -> None:
        """Удаляет объект; ошибки логируются, не падают."""
        try:
            self._storage.delete_object(key=key)
        except Exception:  # noqa: BLE001
            logger.exception("Не удалось удалить объект %s", key)

    def _integrity_domain_error(self, err: IntegrityError) -> DomainError:
        """IntegrityError → 400 с loc по полю."""
        message = str(err)
        if "username" in message:
            return DomainError(
                "username already exists",
                loc=["username"],
                status=HTTPStatus.BAD_REQUEST,
            )
        if "email" in message:
            return DomainError(
                "email already exists",
                loc=["email"],
                status=HTTPStatus.BAD_REQUEST,
            )
        return DomainError("already exists", status=HTTPStatus.BAD_REQUEST)

    def _image_url(self, key: str) -> str:
        return self._storage.build_public_url(key=key)

    def _avatar_url(self, user: User) -> str | None:
        if not user.avatar_key:
            return None
        return self._image_url(user.avatar_key)

    def _private_out(self, user: User) -> UserPrivateOut:
        return UserPrivateOut(
            id=user.pk,
            email=user.email,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            is_subscribed=False,
            avatar=self._avatar_url(user),
        )

    def _user_public(
        self,
        user: User,
        *,
        is_subscribed: bool,
    ) -> UserPublicOut:
        return UserPublicOut(
            id=user.pk,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            is_subscribed=is_subscribed,
            avatar=self._avatar_url(user),
        )

    def _subscription_out(
        self,
        author: User,
        recipes_limit: int,
    ) -> UserWithRecipesPublicOut:
        """Карточка автора с короткой лентой его рецептов.

        Recipe — чужая модель (recipes), читаем только на чтение для
        DTO; кросс-аппный импорт сервиса не нужен и запрещён.
        """
        recipes = Recipe.objects.filter(author=author).order_by(
            "-created_at",
            "-id",
        )
        recipes_count = recipes.count()
        short = [
            RecipeShortOut(
                id=recipe.pk,
                name=recipe.name,
                image=self._image_url(recipe.image_key),
                cooking_time=recipe.cooking_time,
            )
            for recipe in recipes[:recipes_limit]
        ]
        return UserWithRecipesPublicOut(
            id=author.pk,
            username=author.username,
            first_name=author.first_name,
            last_name=author.last_name,
            is_subscribed=True,
            avatar=self._avatar_url(author),
            recipes=short,
            recipes_count=recipes_count,
        )

    def _check_image_key(
        self,
        user: User,
        key: str,
        prefix: str,
    ) -> None:
        """Чужой префикс → 403."""
        if not key.startswith(f"{prefix}/{user.pk}/"):
            raise ImageKeyForbidden()

    def _is_subscribed(
        self,
        viewer_id: int | None,
        author_id: int,
    ) -> bool:
        if viewer_id is None:
            return False
        return Subscription.objects.filter(
            user_id=viewer_id,
            author_id=author_id,
        ).exists()
