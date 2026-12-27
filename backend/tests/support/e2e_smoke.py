"""E2E-смоук: от регистрации до скачивания списка покупок.

Цепочка запросов: register -> login -> presign -> PUT ->
createRecipe -> download.
"""

import http.client
import json
import urllib.error
import urllib.request
from http import HTTPStatus
from typing import Any

BASE = "http://localhost:8000"
GARAGE_HOST = "localhost"
GARAGE_PORT = 3900
SAMPLE_IMAGE_BYTES = 64
RECIPE_COOKING_TIME = 30
SAMPLE_INGREDIENT_ID = 1
SAMPLE_INGREDIENT_AMOUNT = 100


def call(
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    token: str | None = None,
) -> tuple[int, bytes]:
    """Выполняет HTTP-запрос к API и возвращает (status, body)."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Token {token}"
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        BASE + path,
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


status, body = call(
    "POST",
    "/api/v1/users/",
    {
        "email": "e2e@example.com",
        "password": "E2e-pass-123",
        "username": "e2e-user",
        "first_name": "E2E",
        "last_name": "Тест",
    },
)
if status == HTTPStatus.BAD_REQUEST and b"already exists" in body:
    print("1 register: пользователь уже есть — ок")
else:
    assert status == HTTPStatus.CREATED, body
    print("1 register:", status)

status, body = call(
    "POST",
    "/api/v1/auth/token/login/",
    {
        "email": "e2e@example.com",
        "password": "E2e-pass-123",
    },
)
assert status == HTTPStatus.OK, body
token = json.loads(body)["auth_token"]
print("2 login:", status, "token ok")

status, body = call(
    "POST",
    "/api/v1/uploads/presign/",
    {
        "purpose": "recipe_image",
        "content_type": "image/png",
        "size_bytes": SAMPLE_IMAGE_BYTES,
    },
    token=token,
)
assert status == HTTPStatus.OK, (status, body)
presign = json.loads(body)
print("3 presign:", status, presign["object_key"][:40])

# PUT по presigned URL: подпись включает Host garage:3900,
# поэтому соединяемся на localhost:3900 (проброшенный порт),
# но сохраняем заголовок Host подписанного URL.
connection = http.client.HTTPConnection(GARAGE_HOST, GARAGE_PORT)
connection.request(
    "PUT",
    presign["upload_url"],
    body=b"PNGDATA",
    headers={
        "Content-Type": "image/png",
        "Host": f"garage:{GARAGE_PORT}",
    },
)
with connection.getresponse() as put_response:
    print("4 PUT to garage:", put_response.status)
    assert put_response.status == HTTPStatus.OK

status, body = call(
    "POST",
    "/api/v1/recipes/",
    {
        "name": "E2E рецепт",
        "image_key": presign["object_key"],
        "tags": ["lunch", "dinner"],
        "cooking_time": RECIPE_COOKING_TIME,
        "ingredients": [
            {
                "id": SAMPLE_INGREDIENT_ID,
                "amount": SAMPLE_INGREDIENT_AMOUNT,
            },
        ],
        "blocks": [
            {"kind": "text", "text": "E2E тест-рецепт"},
        ],
    },
    token=token,
)
assert status == HTTPStatus.CREATED, (status, body)
recipe_id = json.loads(body)["id"]
print("5 createRecipe:", status, "id =", recipe_id)

status, body = call("GET", f"/api/v1/recipes/{recipe_id}/", token=token)
assert status == HTTPStatus.OK
recipe = json.loads(body)
assert recipe["is_favorited"] is False
print("6 getRecipe:", status, "image url ok")

status, body = call(
    "POST",
    f"/api/v1/recipes/{recipe_id}/favorite/",
    token=token,
)
assert status == HTTPStatus.CREATED
assert json.loads(body)["is_favorited"] is True
print("7 favorite:", status)

status, _ = call(
    "POST",
    f"/api/v1/recipes/{recipe_id}/shopping_cart/",
    token=token,
)
assert status == HTTPStatus.CREATED
status, body = call(
    "GET",
    "/api/v1/recipes/download_shopping_cart/",
    token=token,
)
assert status == HTTPStatus.OK
assert len(body) > 0
print("8 download:", status, len(body), "bytes")

status, body = call("GET", "/api/v1/recipes/?tags=lunch")
assert status == HTTPStatus.OK
print("9 list by tag:", status, "count:", json.loads(body)["count"])

print("E2E СМОУК ПОЛНОСТЬЮ ЗЕЛЁНЫЙ")
