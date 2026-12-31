"""Ссылки писем: фронтовые маршруты и сборка из BASE_URL + токен.

Маршруты принадлежат фронтенду (SPA) и документированы в root.yaml
спеки; здесь - единственное место, знающее соответствие
"тип письма -> маршрут". Токен отписки - отдельный (подписанный,
безсрочный), см. domain/unsubscribe.py.
"""

#: kind письма -> фронтовый маршрут (без ведущего слэша)
KIND_ROUTES: dict[str, str] = {
    "confirm_email": "email-confirm",
    "reset_password": "reset-password/confirm",
}


def build_link(*, base_url: str, kind: str, token: str) -> str:
    """Ссылка из письма: ``{BASE_URL}/{маршрут}?token=...``.

    Чужой/новый kind (рассылки следующего этапа) - ValueError: новый
    маршрут нужно добавлять сюда осознанно, иначе ссылка в письме
    получится битой.
    """
    try:
        route = KIND_ROUTES[kind]
    except KeyError as err:
        msg = f"Для письма kind={kind!r} не задан фронтовый маршрут"
        raise ValueError(msg) from err
    base = base_url.rstrip("/")
    return f"{base}/{route}?token={token}"
