"""Демо-пользователи из recipes.json (идемпотентно по email)."""

from typing import Any

from django.contrib.auth import get_user_model


def upsert_users(payload: dict[str, Any]) -> list[str]:
    """Создаёт отсутствующих (по email); возвращает email созданных.

    Пользователи - авторы рецептов, поэтому сидируются до рецептов;
    повторный сид пропускает существующих (идемпотентность), но
    НАДЁЖНО выключает им рассылки: демо-запись могла быть создана до
    появления mailouts_enabled (на дев-стенде у таких default=True -
    согласия они не давали). Фейковые адреса не должны получать
    письма ни в каком случае: рассылки выключены
    (mailouts_enabled=False) и email не подтверждён
    (email_confirmed_at=None) - массовые рассылки их не затронут
    (см. mailings.domain.policy.recipient_allows).
    """
    user_model = get_user_model()
    created: list[str] = []
    for user_data in payload.get("users", []):
        email = user_data["email"]
        existing = user_model.objects.filter(email=email).first()
        if existing is not None:
            if existing.mailouts_enabled:
                existing.mailouts_enabled = False
                existing.save(update_fields=("mailouts_enabled",))
            continue
        user_model.objects.create_user(
            email=email,
            username=user_data["username"],
            first_name=user_data["first_name"],
            last_name=user_data["last_name"],
            password=user_data["password"],
            mailouts_enabled=False,
            email_confirmed_at=None,
        )
        created.append(email)
    return created
