"""Модульные тесты сервисного слоя AuthUsersService."""

from http import HTTPStatus

import pytest
from django.test import TestCase

from api.errors import (
    DomainError,
    ImageKeyForbidden,
    ImageKeyNotFound,
)
from api.generated.actor import AnonActor, AuthActor
from api.generated.contracts import (
    GetUserCommand,
    LoginCommand,
    RegisterUserCommand,
    UpdateAvatarCommand,
)
from foodgram.infra.di import resolve
from foodgram.infra.storage import InMemoryStorage
from foodgram.logic import AuthUsersService
from foodgram.models import (
    AuthToken,
    User,
)

pytestmark = pytest.mark.db


def _actor_for(user: User, token_key: str = "test-token") -> AuthActor:
    return AuthActor(
        user_id=user.pk,
        token_key=token_key,
        viewer_id=user.pk,
    )


@pytest.fixture
def auth_users_service() -> AuthUsersService:
    """Резолвит AuthUsersService из тестового DI-контейнера."""
    return resolve(AuthUsersService)


def test_logout_deletes_only_current_token(
    auth_users_service: AuthUsersService,
    user: User,
) -> None:
    """Logout отзывает только текущий токен, не затрагивая другие сессии."""
    current_token, _ = AuthToken.issue(user=user, name="device-1")
    other_token, _ = AuthToken.issue(user=user, name="device-2")

    auth_users_service.logout(
        actor=_actor_for(user, token_key=current_token.key),
    )

    assert not AuthToken.objects.filter(pk=current_token.pk).exists()
    assert AuthToken.objects.filter(pk=other_token.pk).exists()


def test_inactive_user_cannot_login_or_access_profile(
    auth_users_service: AuthUsersService,
    user: User,
) -> None:
    """Неактивный пользователь получает 401 на login и get_current_user."""
    user.is_active = False
    user.save(update_fields=("is_active",))

    with pytest.raises(DomainError) as login_err:
        auth_users_service.login(
            command=LoginCommand(email=user.email, password="secret-pass-1"),
        )
    assert login_err.value.status == HTTPStatus.UNAUTHORIZED

    with pytest.raises(DomainError) as profile_err:
        auth_users_service.get_current_user(actor=_actor_for(user))
    assert profile_err.value.status == HTTPStatus.UNAUTHORIZED


def test_register_user_validates_email_and_uniqueness_loc(
    auth_users_service: AuthUsersService,
    user: User,
) -> None:
    """Ошибка формата email и дубликаты возвращают 400 с точным loc."""
    with pytest.raises(DomainError) as bad_email:
        auth_users_service.register_user(
            command=RegisterUserCommand(
                email="not-an-email",
                password="secret-pass-1",
                username="unique_user",
                first_name="Имя",
                last_name="Фамилия",
            ),
        )
    assert bad_email.value.status == HTTPStatus.BAD_REQUEST
    assert bad_email.value.loc == ["email"]

    with pytest.raises(DomainError) as dup_username:
        auth_users_service.register_user(
            command=RegisterUserCommand(
                email="new@example.com",
                password="secret-pass-1",
                username=user.username,
                first_name="Имя",
                last_name="Фамилия",
            ),
        )
    assert dup_username.value.status == HTTPStatus.BAD_REQUEST
    assert dup_username.value.loc == ["username"]

    with pytest.raises(DomainError) as dup_email:
        auth_users_service.register_user(
            command=RegisterUserCommand(
                email=user.email,
                password="secret-pass-1",
                username="unique_user_2",
                first_name="Имя",
                last_name="Фамилия",
            ),
        )
    assert dup_email.value.status == HTTPStatus.BAD_REQUEST
    assert dup_email.value.loc == ["email"]


def test_update_and_delete_avatar_storage_lifecycle(
    auth_users_service: AuthUsersService,
    storage: InMemoryStorage,
    user: User,
    another_user: User,
) -> None:
    """Проверка префикса, наличия объекта в storage и удаления по on_commit."""
    foreign_key = f"avatars/{another_user.pk}/avatar.png"
    with pytest.raises(ImageKeyForbidden):
        auth_users_service.update_avatar(
            actor=_actor_for(user),
            command=UpdateAvatarCommand(avatar_key=foreign_key),
        )

    missing_key = f"avatars/{user.pk}/missing.png"
    with pytest.raises(ImageKeyNotFound):
        auth_users_service.update_avatar(
            actor=_actor_for(user),
            command=UpdateAvatarCommand(avatar_key=missing_key),
        )

    valid_key = f"avatars/{user.pk}/valid.png"
    storage.put(key=valid_key, content=b"png", content_type="image/png")
    updated = auth_users_service.update_avatar(
        actor=_actor_for(user),
        command=UpdateAvatarCommand(avatar_key=valid_key),
    )
    assert updated.avatar is not None
    assert valid_key in updated.avatar

    with TestCase.captureOnCommitCallbacks(execute=True):
        auth_users_service.delete_avatar(actor=_actor_for(user))

    assert storage.head_object(key=valid_key) is None
    profile = auth_users_service.get_user(
        actor=AnonActor(viewer_id=user.pk, token_key="test-token"),
        command=GetUserCommand(user_id=user.pk),
    )
    assert profile.avatar is None
