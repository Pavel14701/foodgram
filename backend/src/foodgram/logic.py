"""Фасад доменной логики "пользователи и авторизация".

Класс AuthUsersService - контракт кодогена: генератор сканирует AST
файлов ``src/*/logic.py`` (топ-левел классы -> публичные методы ->
kw-only параметры, см. tools/codegen/src/contract_codegen/universal/
introspect.py) и связывает операции спеки с методами по именам,
поэтому сигнатуры методов прибиты. Реализация разложена по
ответственности:

- services/authentication.py - логин/логаут, смена и сброс пароля;
- services/profiles.py - регистрация, /me (чтение и PATCH), списки,
  аватары;
- services/email_confirmation.py - подтверждение email, resend,
  отписка от рассылок;
- services/subscriptions.py - подписки + аннотации "подписан ли";
- presentation/dto.py - сборка контрактных карточек и пагинация;
- repositories/tokens.py - жизненный цикл AuthToken (данные);
  repositories/email_tokens.py - одноразовые токены писем;
  domain/tokens.py - хэширование/генерация ключей;
- domain/constants.py - сообщения/namespace HTTP-контракта.

Фасад - только DI и делегирование. Чтение чужой модели Recipe для
ленты подписок живёт в dto.py: импорт моделей между приложениями -
штатный Django, импорт СЕРВИСОВ чужого приложения запрещён. Исходящая
почта приходит портом OutboxPort (адаптер - приложение mailings,
связку делает infra/di.py), письма отправляет mail-worker.
"""

from api.generated.actor import AnonActor, AuthActor
from api.generated.contracts import (
    ChangePasswordCommand,
    ConfirmEmailCommand,
    GetUserCommand,
    ListSubscriptionsCommand,
    ListUsersCommand,
    LoginCommand,
    RegisterUserCommand,
    ResendEmailConfirmCommand,
    ResetPasswordCommand,
    ResetPasswordConfirmCommand,
    SubscribeCommand,
    UnsubscribeCommand,
    UnsubscribeFromMailingsCommand,
    UpdateAvatarCommand,
    UpdateMeCommand,
)
from api.generated.schemas import (
    TokenLoginOut,
    UserPrivateOut,
    UserPublicOut,
    UserWithRecipesPublicOut,
)
from api.pagination import Paginated
from foodgram.infra.ports import OutboxPort
from foodgram.infra.storage import ObjectStoragePort
from foodgram.services import (
    authentication,
    email_confirmation,
    profiles,
    subscriptions,
)


class AuthUsersService:
    """Те же контрактные операции: DI + делегирование по доменам."""

    def __init__(
        self,
        storage: ObjectStoragePort,
        outbox: OutboxPort,
    ) -> None:
        self._storage = storage
        self._outbox = outbox

    # --- auth -----------------------------------------------------------

    def login(self, *, command: LoginCommand) -> TokenLoginOut:
        """Логин по email+паролю; создаёт новый токен."""
        return authentication.login(command=command)

    def logout(self, *, actor: AuthActor) -> None:
        """Удаляет только текущий токен (остальные остаются активны)."""
        authentication.logout(token_key=actor.token_key)

    def change_password(
        self,
        *,
        actor: AuthActor,
        command: ChangePasswordCommand,
    ) -> None:
        """Смена пароля с проверкой текущего."""
        authentication.change_password(
            user_id=actor.user_id,
            command=command,
        )

    def reset_password(self, *, command: ResetPasswordCommand) -> None:
        """Письмо со ссылкой на установку нового пароля (всегда 204)."""
        authentication.reset_password(
            command=command,
            outbox=self._outbox,
        )

    def reset_password_confirm(
        self,
        *,
        command: ResetPasswordConfirmCommand,
    ) -> None:
        """Установка нового пароля по одноразовой ссылке; 204/400."""
        authentication.reset_password_confirm(command=command)

    def confirm_email(self, *, command: ConfirmEmailCommand) -> None:
        """Подтверждение email по ссылке из письма; 204/400 loc=token."""
        email_confirmation.confirm_email(command=command)

    def resend_email_confirm(
        self,
        *,
        command: ResendEmailConfirmCommand,
    ) -> None:
        """Повторная отправка письма подтверждения; всегда 204."""
        email_confirmation.resend_email_confirm(
            command=command,
            outbox=self._outbox,
        )

    def unsubscribe_from_mailings(
        self,
        *,
        command: UnsubscribeFromMailingsCommand,
    ) -> None:
        """Отписка от рассылок по подписанной ссылке; всегда 204."""
        email_confirmation.unsubscribe_from_mailings(command=command)

    # --- users ----------------------------------------------------------

    def register_user(
        self,
        *,
        command: RegisterUserCommand,
    ) -> UserPrivateOut:
        """Регистрация: уникальные email/username, валидный email."""
        return profiles.register_user(
            command=command,
            storage=self._storage,
            outbox=self._outbox,
        )

    def get_current_user(self, *, actor: AuthActor) -> UserPrivateOut:
        """/me - собственный профиль."""
        return profiles.get_current_user(
            user_id=actor.user_id,
            storage=self._storage,
        )

    def update_me(
        self,
        *,
        actor: AuthActor,
        command: UpdateMeCommand,
    ) -> UserPrivateOut:
        """PATCH /me: согласие на рассылки; пустая команда - no-op."""
        return profiles.update_me(
            user_id=actor.user_id,
            command=command,
            storage=self._storage,
        )

    def list_users(
        self,
        *,
        actor: AuthActor,
        command: ListUsersCommand,
    ) -> Paginated[UserPublicOut]:
        """Список пользователей (требует авторизацию)."""
        return profiles.list_users(
            viewer_id=actor.user_id,
            command=command,
            storage=self._storage,
        )

    def get_user(
        self,
        *,
        actor: AnonActor,
        command: GetUserCommand,
    ) -> UserPublicOut:
        """Публичный профиль; 404 если нет."""
        return profiles.get_user(
            viewer_id=actor.viewer_id,
            command=command,
            storage=self._storage,
        )

    def update_avatar(
        self,
        *,
        actor: AuthActor,
        command: UpdateAvatarCommand,
    ) -> UserPrivateOut:
        """PUT аватара: префикс + HeadObject, старый объект - орфан."""
        return profiles.update_avatar(
            user_id=actor.user_id,
            command=command,
            storage=self._storage,
        )

    def delete_avatar(self, *, actor: AuthActor) -> None:
        """Сбрасывает avatar_key; объект storage удаляем после коммита."""
        profiles.delete_avatar(user_id=actor.user_id, storage=self._storage)

    # --- subscriptions ------------------------------------------------------

    def list_subscriptions(
        self,
        *,
        actor: AuthActor,
        command: ListSubscriptionsCommand,
    ) -> Paginated[UserWithRecipesPublicOut]:
        """Авторы, на которых подписан пользователь."""
        return subscriptions.list_subscriptions(
            subscriber_id=actor.user_id,
            command=command,
            storage=self._storage,
        )

    def subscribe(
        self,
        *,
        actor: AuthActor,
        command: SubscribeCommand,
    ) -> UserWithRecipesPublicOut:
        """Подписка; на себя/повторно -> 400; автора нет -> 404."""
        return subscriptions.subscribe(
            subscriber_id=actor.user_id,
            command=command,
            storage=self._storage,
        )

    def unsubscribe(
        self,
        *,
        actor: AuthActor,
        command: UnsubscribeCommand,
    ) -> None:
        """Отписка; автора нет -> 404; не был подписан -> 400."""
        subscriptions.unsubscribe(
            subscriber_id=actor.user_id,
            command=command,
        )
