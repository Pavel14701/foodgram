"""Константы генератора коллекции: пути, раскладка, статусы, образцы.

Единое место для таблиц, от которых зависит вывод: порядок папок и
запросов, переменные коллекции, подстановки в тела, коды статусов для
скриптов и base64-образцы картинок для служебных загрузок.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

BACKEND_ROOT: Path = Path(__file__).resolve().parents[2]
REPO_ROOT: Path = BACKEND_ROOT.parent
BUNDLE_PATH: Path = REPO_ROOT / "postman" / "specs" / "openapi.yaml"
COLLECTION_DIR: Path = REPO_ROOT / "postman" / "collections" / "foodgram"

METHODS: tuple[str, ...] = ("get", "post", "put", "patch", "delete")

TAGS_KEY = "tags"

#: Теги бандла, попадающие в коллекцию, в порядке папок. Auth стоит
#: первым: вход готовит apiKey для всех защищённых запросов.
FOLDER_ORDER: tuple[str, ...] = (
    "Auth",
    "Users",
    "Subscriptions",
    "Mailings",
    "Uploads",
    "Recipes",
    "Ingredients",
    "Tags",
)

FOLDER_DESCRIPTIONS: dict[str, str] = {
    "Users": (
        "Регистрация, профили, аватар, пароль и письма"
        " (подтверждение email, сброс пароля)."
    ),
    "Auth": "Вход по email и выход (выход удаляет только текущий токен).",
    "Subscriptions": "Подписки на авторов и лента их рецептов.",
    "Mailings": "Отписка от массовых рассылок по токену из письма.",
    "Uploads": "Presigned-загрузка файлов в хранилище.",
    "Recipes": (
        "Рецепты: список, создание, обновление, избранное, корзина,"
        " PDF, ссылка."
    ),
    "Ingredients": "Справочник ингредиентов: поиск и get-or-create.",
    "Tags": "Теги: список и get-or-create.",
}

#: Порядок запросов внутри папки: (тег, operationId).
RUN_ORDER: tuple[tuple[str, str], ...] = (
    ("Auth", "login"),
    ("Auth", "logout"),
    ("Users", "registerUser"),
    ("Users", "listUsers"),
    ("Users", "getUser"),
    ("Users", "getCurrentUser"),
    ("Users", "updateMe"),
    ("Users", "updateAvatar"),
    ("Users", "deleteAvatar"),
    ("Users", "changePassword"),
    ("Users", "resetPassword"),
    ("Users", "confirmEmail"),
    ("Users", "resendEmailConfirm"),
    ("Users", "resetPasswordConfirm"),
    ("Subscriptions", "subscribe"),
    ("Subscriptions", "listSubscriptions"),
    ("Subscriptions", "unsubscribe"),
    ("Mailings", "unsubscribeFromMailings"),
    ("Uploads", "createPresignedUpload"),
    ("Recipes", "listRecipes"),
    ("Recipes", "createRecipe"),
    ("Recipes", "getRecipe"),
    ("Recipes", "updateRecipe"),
    ("Recipes", "addFavorite"),
    ("Recipes", "removeFavorite"),
    ("Recipes", "addToShoppingCart"),
    ("Recipes", "removeFromShoppingCart"),
    ("Recipes", "getRecipeLink"),
    ("Recipes", "downloadShoppingCart"),
    ("Recipes", "deleteRecipe"),
    ("Ingredients", "searchIngredients"),
    ("Ingredients", "createIngredient"),
    ("Tags", "listTags"),
    ("Tags", "createTag"),
)

#: Переменные корневого определения. Значения по умолчанию позволяют
#: открыть любой запрос отдельно; автопрогон перезаписывает их скриптами.
COLLECTION_VARIABLES: dict[str, str] = {
    "baseUrl": "http://localhost",
    "apiKey": "",
    # Пользователь, от которого выполняется вход и все защищённые запросы.
    "runnerEmail": "postman-runner@foodgram.test",
    "runnerPassword": "Postman-12345",
    "runnerUsername": "postman-runner",
    "runnerFirstName": "Постман",
    "runnerLastName": "Раннер",
    # Пользователь, создаваемый запросом "Регистрация" (email уникален).
    "testEmail": "postman-user@foodgram.test",
    "testPassword": "Postman-12345",
    "testUsername": "postman-user",
    "testFirstName": "Иван",
    "testLastName": "Тестов",
    "confirmToken": "",
    "userId": "42",
    "recipeId": "7",
    "imageKey": "",
    "avatarKey": "",
    "ingredientId1": "1",
    "ingredientId2": "2",
    "ingredientId3": "3",
    "myId": "",
    "originalApiKey": "",
}

ROOT_DESCRIPTION = """\
Коллекция сгенерирована из контракта postman/specs/openapi.yaml
(python -m scripts.postman_collection, см. backend/scripts): одна папка
на тег контракта, один запрос на каждую операцию API, имена и тела
запросов взяты из контракта.

Переменные (в Postman меняются в свойствах коллекции, при запуске
через CLI передаются флагом --env-var имя=значение):
- baseUrl - адрес API, по умолчанию http://localhost; локальный стенд
  работает на http://localhost:8000.
- apiKey - значение заголовка Authorization в форме
  "Token <auth_token>". Заполняется автоматически после запроса "Вход".
- runnerEmail, runnerPassword, runnerUsername, runnerFirstName,
  runnerLastName - данные пользователя, от которого выполняется вход;
  перед входом скрипт запроса "Вход" регистрирует его, если такого
  email ещё нет.
- testEmail, testPassword, testUsername, testFirstName, testLastName -
  данные второго пользователя, создаваемого запросом "Регистрация".
- userId, recipeId - значения path-параметров; при прогоне всей
  коллекции подставляются автоматически (Список пользователей и
  Создать рецепт сохраняют реальные id).
- imageKey, avatarKey - ключи объектов в хранилище; заполняются
  скриптами после presign и служебной загрузки файла.
- confirmToken - одноразовый токен из письма (подтверждение email или
  сброс пароля). В автопрогоне пуст: соответствующие запросы проверяют
  задокументированный ответ 400.

Прогон сверху вниз создаёт двух тестовых пользователей, один рецепт,
избранное, корзину и подписку. После прогона удалите тестовые данные:
postman/clear_db.sh (он удаляет пользователей с фиксированными
именами, включая postman-runner и postman-user, и созданные ими
ингредиенты и теги).

Загрузка файла: "Получить presigned PUT URL" возвращает upload_url и
object_key; файл заливается на upload_url методом PUT с Content-Type,
равным content_type из presign, и без заголовка Authorization; затем
object_key передаётся как image_key / avatar_key / upload_key.
Скрипты коллекции выполняют presign и загрузку автоматически перед
"Создать рецепт" и "Обновить аватар".
"""

#: Поля тела запроса, заменяемые на переменные (строковые значения).
BODY_VARS: dict[str, dict[str, str]] = {
    "login": {
        "email": "{{runnerEmail}}",
        "password": "{{runnerPassword}}",
    },
    "registerUser": {
        "email": "{{testEmail}}",
        "password": "{{testPassword}}",
        "username": "{{testUsername}}",
        "first_name": "{{testFirstName}}",
        "last_name": "{{testLastName}}",
    },
    "changePassword": {
        "current_password": "{{runnerPassword}}",
        "new_password": "{{runnerPassword}}",
    },
    "resetPassword": {"email": "{{testEmail}}"},
    "confirmEmail": {"token": "{{confirmToken}}"},
    "resendEmailConfirm": {"email": "{{testEmail}}"},
    "resetPasswordConfirm": {
        "token": "{{confirmToken}}",
        "new_password": "{{testPassword}}",
    },
    "updateAvatar": {"avatar_key": "{{avatarKey}}"},
    "createRecipe": {"image_key": "{{imageKey}}"},
}

#: Числовые поля тела, заменяемые на переменные без кавычек:
#: operationId -> (секция массива, индекс, имя переменной).
NUMERIC_BODY_VARS: dict[str, tuple[tuple[str, int, str], ...]] = {
    "createRecipe": (
        ("ingredients", 0, "ingredientId1"),
        ("ingredients", 1, "ingredientId2"),
        ("ingredients", 2, "ingredientId3"),
    ),
}

#: Path-параметры контракта, заменяемые на переменные коллекции.
PATH_VARS: dict[str, str] = {
    "user_id": "{{userId}}",
    "recipe_id": "{{recipeId}}",
}

#: Accept для ответов не с JSON (по media type success-ответа).
ACCEPT_BY_MEDIA_TYPE: dict[str, str] = {"application/pdf": "application/pdf"}

#: Границы success-кодов и порог клиентских ошибок (для примеров).
SUCCESS_MIN = 200
SUCCESS_MAX = 300
CLIENT_ERROR_MIN = 400
THROTTLED_CODE = 429

STATUS_TEXT: dict[int, str] = {
    200: "OK",
    201: "Created",
    204: "No Content",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    422: "Unprocessable Entity",
    429: "Too Many Requests",
}

#: Имена примеров-ошибок по коду (соответствуют общим компонентам).
ERROR_EXAMPLE_NAME: dict[int, str] = {
    400: "Ошибка валидации (400)",
    401: "Не авторизован (401)",
    403: "Нет прав (403)",
    404: "Не найдено (404)",
    422: "Ответ не совпал с ResponseSpec (422)",
    429: "Слишком много попыток (429)",
}

#: Тело 429: у компонента TooManyRequests примера в контракте нет.
TOO_MANY_REQUESTS_BODY: dict[str, Any] = {
    "detail": [
        {
            "msg": "Слишком много попыток, повторите позже.",
            "type": "throttled",
        },
    ],
}

#: Картинки 1x1 px для служебных PUT в хранилище (содержимое не
#: проверяется, объект должен просто существовать).
PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8"
    "z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
JPEG_BASE64 = (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAUDBAQEAwUEBAQFBQUGBwwIBwcHBw8L"
    "CwkMEQ8SEhEPERETFhwXExQaFRERGCEYGh0dHx8fExciJCIeJBweHx7/2wBDAQU"
    "FBQcGBw4ICA4eFBEUHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4"
    "eHh4eHh4eHh4eHh4eHh7/wAARCAABAAEDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQE"
    "AAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRI"
    "hMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk"
    "6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5i"
    "ZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6er"
    "x8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREA"
    "AgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAV"
    "YnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hp"
    "anN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPE"
    "xcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDj"
    "aKKK/OT91P/Z"
)

#: Коды успеха для проверок скриптами; для подтверждения email и сброса
#: пароля допустим и 400 (в автопрогоне токен из письма отсутствует).
ASSERTED_STATUS: dict[str, tuple[int, ...]] = {
    "login": (200,),
    "logout": (204,),
    "registerUser": (201, 429),
    "listUsers": (200,),
    "getUser": (200,),
    "getCurrentUser": (200,),
    "updateMe": (200,),
    "updateAvatar": (200,),
    "deleteAvatar": (204,),
    "changePassword": (204,),
    "resetPassword": (204, 429),
    "confirmEmail": (204, 400),
    "resendEmailConfirm": (204, 429),
    "resetPasswordConfirm": (204, 400),
    "subscribe": (201,),
    "listSubscriptions": (200,),
    "unsubscribe": (204,),
    "unsubscribeFromMailings": (204,),
    "createPresignedUpload": (200,),
    "listRecipes": (200,),
    "createRecipe": (201,),
    "getRecipe": (200,),
    "updateRecipe": (200,),
    "addFavorite": (201,),
    "removeFavorite": (204,),
    "addToShoppingCart": (201,),
    "removeFromShoppingCart": (204,),
    "getRecipeLink": (200,),
    "downloadShoppingCart": (200,),
    "deleteRecipe": (204,),
    "searchIngredients": (200,),
    "createIngredient": (201,),
    "listTags": (200,),
    "createTag": (201,),
}


class GenerationError(Exception):
    """Громкая ошибка генерации (сообщение по-русски)."""
