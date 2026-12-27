"""Константы домена "пользователи и авторизация".

HTTP-поверхность домена: сообщения ошибок (попадают в тело ответа API
и проверяются контрактными/e2e-тестами), имена throttle-окон (namespace
ключей кэша лимитера - устойчивая связка с middleware и тестами) и
префикс ключей аватаров в object storage (layout, о котором знает и
фронтенд). TTL токена и лимиты anti-bruteforce живут в settings.py
(AUTH_TOKEN_TTL_DAYS, AUTH_THROTTLE_*): источник правды один,
константами здесь их не дублируем.
"""

# --- throttle-окна (namespace кэша api.throttle) --------------------------

#: Неуспешные попытки логина (счётчик на email)
LOGIN_THROTTLE_SCOPE = "login-failed"
#: Попытки регистрации (анти-спам, считаются и успешные)
REGISTER_THROTTLE_SCOPE = "register"
#: Запросы сброса пароля (письмо со ссылкой; лимит важнее писем)
RESET_THROTTLE_SCOPE = "reset"
#: Повторные отправки письма подтверждения email (окно на email)
RESEND_THROTTLE_SCOPE = "resend-confirm"

# --- object storage -------------------------------------------------------

#: Все ключи аватаров лежат под префиксом "avatars/<user_id>/...";
#: чужой префикс запрещён (см. profiles._check_avatar_key)
AVATAR_KEY_PREFIX = "avatars"

# --- сообщения ошибок (HTTP-контракт) --------------------------------------

#: Логин: сработал anti-bruteforce счётчик неуспешных попыток
ERR_LOGIN_THROTTLED = "too many failed login attempts, try again later"
#: Логин: нет пользователя/неактивен/неверный пароль - один ответ,
#: чтобы не раскрывать существование учёток
ERR_BAD_CREDENTIALS = "No active account found with the given credentials"
#: Актёр ссылается на несуществующего/деактивированного пользователя
ERR_USER_NOT_ACTIVE = "user is not active"
#: Смена пароля: current_password не совпал
ERR_WRONG_CURRENT_PASSWORD = "wrong current password"
#: Регистрация: повторный username (IntegrityError -> 400 с loc)
ERR_USERNAME_EXISTS = "username already exists"
#: Регистрация: повторный email (IntegrityError -> 400 с loc)
ERR_EMAIL_EXISTS = "email already exists"
#: Регистрация: конфликт по неописанному полю
ERR_ALREADY_EXISTS = "already exists"
#: Публичный профиль: пользователя нет
ERR_USER_NOT_FOUND = "user not found"
#: Подписки: автора нет
ERR_AUTHOR_NOT_FOUND = "author not found"
#: Подписка: повторная
ERR_ALREADY_SUBSCRIBED = "already subscribed"
#: Подписка на себя
ERR_SUBSCRIBE_SELF = "you cannot subscribe to yourself"
#: Отписка без подписки
ERR_NOT_SUBSCRIBED = "you are not subscribed to this author"
#: Одноразовый email-токен (подтверждение/сброс) недействителен:
#: просрочен, уже использован, чужой kind или не существует -
#: ОДНО сообщение (не раскрываем, какая именно причина)
ERR_EMAIL_TOKEN_INVALID = "invalid or expired email link"
