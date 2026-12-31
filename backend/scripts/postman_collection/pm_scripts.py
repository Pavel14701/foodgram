"""Скрипты запросов коллекции: проверки статусов и связь данных прогона.

beforeRequest-скрипты готовят данные автопрогона (регистрация перед
входом, свежий токен перед выходом, presign и загрузка файла, подбор
id ингредиентов); afterResponse-скрипты проверяют статус и сохраняют
переменные (токен, id пользователя и рецепта, ключ загрузки).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from scripts.postman_collection.constants import (
    ASSERTED_STATUS,
    JPEG_BASE64,
    PNG_BASE64,
)


def _assert_status(summary: str, codes: Sequence[int]) -> str:
    """Код проверки статуса после ответа (+ допустимые варианты)."""
    expected = " или ".join(str(code) for code in codes)
    codes_js = ", ".join(str(code) for code in codes)
    return "\n".join(
        (
            f'pm.test("{summary}: статус {expected}", function () {{',
            f"    pm.expect([{codes_js}]).to.include(pm.response.code);",
            "});",
        )
    )


def _login_after(summary: str) -> str:
    return "\n".join(
        (
            _assert_status(summary, [200]),
            "if (pm.response.code === 200) {",
            "    pm.collectionVariables.set(",
            '        "apiKey",',
            '        "Token " + pm.response.json().auth_token,',
            "    );",
            "}",
        )
    )


def _register_after(summary: str) -> str:
    return "\n".join(
        (
            _assert_status(summary, [201]),
            "if (pm.response.code === 201) {",
            "    pm.collectionVariables.set(",
            '        "myId",',
            "        String(pm.response.json().id),",
            "    );",
            "}",
        )
    )


def _list_users_after(summary: str) -> str:
    return "\n".join(
        (
            _assert_status(summary, [200]),
            "if (pm.response.code !== 200) { return; }",
            "const list = pm.response.json().page.object_list;",
            'const myId = Number(pm.variables.get("myId"));',
            "const foreign = list.find(function (item) {",
            "    return item.id !== myId;",
            "});",
            "if (foreign) {",
            '    pm.collectionVariables.set("userId", String(foreign.id));',
            "}",
        )
    )


def _recipe_after(summary: str) -> str:
    return "\n".join(
        (
            _assert_status(summary, [201]),
            "if (pm.response.code === 201) {",
            "    pm.collectionVariables.set(",
            '        "recipeId",',
            "        String(pm.response.json().id),",
            "    );",
            "}",
        )
    )


def _login_before() -> str:
    return "\n".join(
        (
            "// Если пользователя ещё нет (чистый стенд), создаём его",
            "// служебным запросом регистрации перед входом.",
            "pm.sendRequest({",
            '    url: pm.variables.get("baseUrl")',
            '        + "/api/v1/auth/token/login/",',
            '    method: "POST",',
            '    header: { "Content-Type": "application/json" },',
            '    body: { mode: "raw", raw: JSON.stringify({',
            '        email: pm.variables.get("runnerEmail"),',
            '        password: pm.variables.get("runnerPassword"),',
            "    }) },",
            "}, function (err, res) {",
            "    if (err || res.code !== 200) {",
            "        const vars = pm.variables;",
            "        pm.sendRequest({",
            '            url: vars.get("baseUrl") + "/api/v1/users/",',
            '            method: "POST",',
            '            header: { "Content-Type": "application/json" },',
            '            body: { mode: "raw", raw: JSON.stringify({',
            '                email: vars.get("runnerEmail"),',
            '                password: vars.get("runnerPassword"),',
            '                username: vars.get("runnerUsername"),',
            '                first_name: vars.get("runnerFirstName"),',
            '                last_name: vars.get("runnerLastName"),',
            "            }) },",
            "        }, function () {});",
            "    }",
            "});",
        )
    )


def _logout_before() -> str:
    return "\n".join(
        (
            "// Выход инвалидирует только текущий токен. Получаем свежий",
            "// токен и выходим именно с ним, чтобы не рвать цепочку",
            "// последующих запросов: исходный сохраняем в originalApiKey",
            "// и возвращаем в afterResponse-скрипте.",
            "pm.collectionVariables.set(",
            '    "originalApiKey",',
            '    pm.variables.get("apiKey"),',
            ");",
            "pm.sendRequest({",
            '    url: pm.variables.get("baseUrl")',
            '        + "/api/v1/auth/token/login/",',
            '    method: "POST",',
            '    header: { "Content-Type": "application/json" },',
            '    body: { mode: "raw", raw: JSON.stringify({',
            '        email: pm.variables.get("runnerEmail"),',
            '        password: pm.variables.get("runnerPassword"),',
            "    }) },",
            "}, function (err, res) {",
            "    if (!err && res.code === 200) {",
            "        pm.collectionVariables.set(",
            '            "apiKey",',
            '            "Token " + res.json().auth_token,',
            "        );",
            "    }",
            "});",
        )
    )


def _logout_after(summary: str) -> str:
    return "\n".join(
        (
            _assert_status(summary, [204]),
            "// Возвращаем исходный токен: свежий уже инвалидирован.",
            "pm.collectionVariables.set(",
            '    "apiKey",',
            '    pm.variables.get("originalApiKey"),',
            ");",
        )
    )


def _presign_after(summary: str) -> str:
    return "\n".join(
        (
            _assert_status(summary, [200]),
            "if (pm.response.code !== 200) { return; }",
            "const data = pm.response.json();",
            'pm.collectionVariables.set("imageKey", data.object_key);',
            "// Заливаем байты картинки на upload_url: PUT без Authorization.",
            "pm.sendRequest({",
            "    url: data.upload_url,",
            '    method: "PUT",',
            '    header: { "Content-Type": "image/jpeg" },',
            f'    body: {{ mode: "raw", raw: atob("{JPEG_BASE64}") }},',
            "}, function () {});",
        )
    )


def _avatar_before() -> str:
    return "\n".join(
        (
            "// Загружаем картинку аватара: presign, затем PUT файла в",
            "// хранилище (без Authorization, Content-Type = content_type).",
            "pm.sendRequest({",
            '    url: pm.variables.get("baseUrl")',
            '        + "/api/v1/uploads/presign/",',
            '    method: "POST",',
            "    header: {",
            '        "Content-Type": "application/json",',
            '        "Authorization": pm.variables.get("apiKey"),',
            "    },",
            '    body: { mode: "raw", raw: JSON.stringify({',
            '        purpose: "avatar",',
            '        content_type: "image/png",',
            "        size_bytes: 512",
            "    }) },",
            "}, function (err, res) {",
            "    if (err || res.code !== 200) { return; }",
            "    const data = res.json();",
            '    pm.collectionVariables.set("avatarKey", data.object_key);',
            "    pm.sendRequest({",
            "        url: data.upload_url,",
            '        method: "PUT",',
            '        header: { "Content-Type": "image/png" },',
            f'        body: {{ mode: "raw", raw: atob("{PNG_BASE64}") }},',
            "    }, function () {});",
            "});",
        )
    )


def _ingredients_before() -> str:
    return "\n".join(
        (
            "// Подставляем реальные id ингредиентов из справочника стенда.",
            "pm.sendRequest({",
            '    url: pm.variables.get("baseUrl")',
            '        + "/api/v1/ingredients/?limit=3",',
            '    method: "GET",',
            "}, function (err, res) {",
            "    if (err || res.code !== 200) { return; }",
            "    const rows = res.json().page.object_list;",
            "    const names = [",
            '        "ingredientId1",',
            '        "ingredientId2",',
            '        "ingredientId3",',
            "    ];",
            "    rows.forEach(function (row, index) {",
            "        if (index < names.length) {",
            "            pm.collectionVariables.set(",
            "                names[index],",
            "                String(row.id),",
            "            );",
            "        }",
            "    });",
            "});",
        )
    )


#: beforeRequest-скрипты: подготовка данных прогона перед запросом.
BEFORE_BUILDERS: dict[str, Callable[[], str]] = {
    "login": _login_before,
    "logout": _logout_before,
    "updateAvatar": _avatar_before,
    "createRecipe": _ingredients_before,
}

#: afterResponse-скрипты: проверка статуса плюс связывание данных
#: (сохранение токена, id пользователя и рецепта, ключа загрузки).
AFTER_BUILDERS: dict[str, Callable[[str], str]] = {
    "login": _login_after,
    "logout": _logout_after,
    "registerUser": _register_after,
    "listUsers": _list_users_after,
    "createRecipe": _recipe_after,
    "createPresignedUpload": _presign_after,
}

#: Пояснения к допустимым кодам, не равным стандартному успеху.
AFTER_NOTES: dict[str, str] = {
    "confirmEmail": (
        "// Токен в письме одноразовый; в автопрогоне confirmToken\n"
        "// пуст, поэтому допустимы оба задокументированных исхода.\n"
    ),
    "resetPasswordConfirm": (
        "// Токен в письме одноразовый; в автопрогоне confirmToken\n"
        "// пуст, поэтому допустимы оба задокументированных исхода.\n"
    ),
    "resetPassword": (
        "// 429 допустим: лимит писем на один email может быть\n"
        "// исчерпан предыдущими прогонами.\n"
    ),
    "registerUser": (
        "// 429 допустим: лимит регистраций может быть исчерпан\n"
        "// предыдущими прогонами с того же адреса.\n"
    ),
    "resendEmailConfirm": (
        "// 429 допустим: лимит повторных отправок может быть\n"
        "// исчерпан предыдущими прогонами.\n"
    ),
}


def _scripts_for(operation_id: str, summary: str) -> list[dict[str, str]]:
    """Скрипты запроса: проверки статуса и связывание данных прогона."""
    scripts: list[dict[str, str]] = []
    before = BEFORE_BUILDERS.get(operation_id)
    if before is not None:
        scripts.append(
            {
                "type": "beforeRequest",
                "language": "text/javascript",
                "code": before(),
            }
        )
    builder = AFTER_BUILDERS.get(operation_id)
    after = (
        builder(summary)
        if builder is not None
        else _assert_status(summary, ASSERTED_STATUS[operation_id])
    )
    note = AFTER_NOTES.get(operation_id)
    if note is not None:
        after = note + after
    scripts.append(
        {
            "type": "afterResponse",
            "language": "text/javascript",
            "code": after,
        }
    )
    return scripts
