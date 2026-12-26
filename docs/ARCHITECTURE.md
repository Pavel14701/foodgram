# Архитектура Foodgram

Обзор устройства проекта и связей между частями. Диаграммы — Mermaid,
рендерятся непосредственно на GitHub. Специализированные разделы вынесены
в соседние документы:

- [BACKEND.md](BACKEND.md) — устройство бэкенда: аппы, слои, модели, токены, ошибки, команды.
- [FRONTEND.md](FRONTEND.md) — устройство фронтенда: слои данных, генерируемые типы, тесты.
- [TESTING.md](TESTING.md) — стратегия тестирования и запуск всех проверок.
- [CI.md](CI.md) — конвейер CI/CD: workflow, проверки, публикация образов.

Порядок чтения для нового разработчика:

1. [README](../README.md) — запуск проекта.
2. Этот файл — карта системы.
3. [Спека контракта](../postman/specs/root.yaml) — что умеет API.
4. [BACKEND.md](BACKEND.md) и [FRONTEND.md](FRONTEND.md) — по своему направлению.

## 1. Системный контекст

Один пользовательский процесс — браузер. SPA раздаёт nginx, вызовы API он же
проксирует на gunicorn. Файлы (изображения рецептов, аватары) хранятся в
Garage (S3-совместимое хранилище) и отдаются через отдельный публичный прокси.

```mermaid
graph LR
    Browser["Браузер<br/>React 19 SPA"]

    subgraph prod["Прод-стек: infra/docker-compose.yml"]
        NGINX["nginx<br/>SPA + прокси /api/"]
        GUNI["gunicorn<br/>foodgram.wsgi"]
        PG[("PostgreSQL 16")]
        REDIS[("Redis 7<br/>кэш каталога")]
        GARAGE[("Garage v1.0.1<br/>S3-хранилище")]
        SPX["storage-proxy nginx<br/>публичные GET файлов"]
        BOOT["garage-bootstrap<br/>ключи и бакет, идемпотентный"]
    end

    Browser -->|http://localhost| NGINX
    NGINX -->|"SPA (статика)"| Browser
    NGINX -->|"/api/v1/** → :8000"| GUNI
    GUNI --> PG
    GUNI --> REDIS
    GUNI -->|"S3 API :3900"| GARAGE
    Browser -->|"presign-PUT файлов"| GARAGE
    Browser -->|"GET изображений :3902"| SPX
    SPX -->|"s3_web"| GARAGE
    BOOT -.->|"разовая инициализация"| GARAGE
```

Основной принцип проекта: **контракт опережает код**. `postman/specs/` —
единственный источник истины об API; транспорт бэкенда, типы фронтенда и
Postman-коллекции из него производятся, а не пишутся вручную.

## 2. Стек и причины выбора

| Технология | Почему выбрана | Какие альтернативы рассматривались |
|---|---|---|
| Django 6 | зрелый ORM с миграциями и ограничениями на уровне БД, готовая админка для операторов, экосистема; требования дипломного задания формулируются в терминах Django | самописный ASGI-сервис (пришлось бы писать миграции/админку/ORM вручную) |
| django-modern-rest (dmr) | REST поверх Django с типизированными msgspec-контрактами и генерацией OpenAPI из кода; контроллеры не зависят от форматов | Django REST Framework: сериализаторы слабо типизированы, схема OpenAPI требует ручного согласования с кодом |
| msgspec | валидирующий разбор с ограничениями (`Meta`) прямо на границе HTTP; скорость и строгие типы | pydantic (медленнее на горячем пути), ручной разбор JSON (нет декларативных ограничений) |
| PostgreSQL 16 | реляционная модель с внешними ключами, ограничениями уникальности и транзакциями — предметная область «пользователи–рецепты–связки» реляционная по природе | SQLite (только разработка: нет клиент-серверной конкурентности), document-БД (связки many-to-many выражены хуже) |
| Redis 7 | простой кэш каталога тегов/ингредиентов с версионированием ключей | memcached (нет структур данных), кэш в памяти процесса (теряется при рестарте, не делится между воркерами) |
| Garage (S3) | самостоятельное S3-совместимое хранилище в одном бинарнике: presign-загрузка напрямую от клиента, не занимает Django | S3-облако (внешняя зависимость и расход), MinIO (тяжелее для дипломного стенда), файлы на диске Django (нет presign-модели) |
| React 19 + TypeScript strict | крупнейшая экосистема SPA, статическая типизация на уровне сборки | Vue/Svelte (меньше материалов по интеграции с генерируемыми типами), JavaScript без типов (нет контроля контракта на клиенте) |
| Vite | быстрый dev-сервер и сборка | webpack (медленнее и многословнее конфигурация) |
| TanStack Query | управление серверным состоянием: кэш, ретраи, инвалидация после мутаций | Redux/RTK Query (больше шаблонного состояния), чистый useEffect (ручное кэширование, гонки) |
| uv | единый менеджер зависимостей и workspace: кодогенератор живёт в том же репозитории как отдельный пакет | pip + requirements (нет lock/workspace), poetry (медленнее, workspace-механика слабее) |
| Sass | токены дизайн-системы (переменные, миксины) и модульные стили | Tailwind (другая модель, конфликтует с унаследованной вёрсткой шаблона), чистый CSS (нет переиспользования токенов) |
| fpdf2 | лёгкая генерация PDF без системных зависимостей | weasyprint (тяжёлые системные зависимости), reportlab (сложнее API) |
| dishka | DI по протоколам: подмена реализации на InMemory в тестах без правок кода | ручная сборка зависимостей (нет единой точки подмены), django-injector (другой стиль, меньше контроля scope) |

Ключевое решение над стеком — **контракт-first**: одна спека является
источником для транспортного кода бэкенда, типов фронтенда, линтера и
Postman-коллекции. Это устраняет целый класс ошибок «спека разошлась с
кодом» и делает версии API проверяемыми (см. [BACKEND.md §5](BACKEND.md#5-версионирование-api)).

## 3. Раскладка репозитория

```text
foodgram/
├── postman/
│   ├── specs/                  # ИСХОДНИКИ контракта (изменяются только здесь)
│   │   ├── root.yaml           #   info, tags, servers, securitySchemes
│   │   ├── paths/*.yaml        #   6 тематических файлов путей (19 путей /api/v1/**)
│   │   ├── schemas/*.yaml      #   5 файлов схем DTO
│   │   ├── parameters.yaml     #   Page, Limit, UserId, RecipeId
│   │   ├── responses.yaml      #   типовые ответы ошибок (400/401/403/404/422)
│   │   └── openapi.yaml        #   БАНДЛ — артефакт bundle_spec.py, коммитится
│   ├── collections/foodgram/   # Postman-коллекция (v12 Local View), пути /api/v1/
│   └── clear_db.sh             # удаление тестовых пользователей
├── backend/
│   ├── src/
│   │   ├── api/                # апп "api": транспортный слой контракта (без моделей)
│   │   │   ├── generated/      #   10 файлов из кодогенератора — не изменять вручную
│   │   │   ├── errors.py       #   типы DomainError и глобальный обработчик ошибок
│   │   │   ├── token_auth.py   #   HeaderTokenAuth с политикой required/optional
│   │   │   ├── docs_access.py  #   staff-доступ к redoc/swagger/openapi.json в проде
│   │   │   ├── pagination.py   #   пагинация DMR
│   │   │   ├── renderers.py    #   text/plain (raw-ответы) и заголовки PDF
│   │   │   └── request.py      #   помощники акторов (required_user и т.п.)
│   │   ├── foodgram/           # корневой апп: настройки проекта и домен пользователей
│   │   │   ├── settings.py     #   INSTALLED_APPS, middleware, кэш, S3, БД
│   │   │   ├── urls.py         #   admin/, api.generated.urls, /api/docs/ (staff)
│   │   │   ├── models.py       #   User, AuthToken, Subscription (+hash_token)
│   │   │   ├── logic.py        #   AuthUsersService: вход, профили, пароли, аватар, подписки
│   │   │   ├── admin.py        #   UserAdmin, SubscriptionAdmin (только чтение)
│   │   │   ├── infra/          #   di.py (dishka), storage.py (S3), auth.py, pdf.py
│   │   │   ├── management/     #   seed_demo, clear_catalog_cache,
│   │   │   │                   #   purge_expired_tokens, bootstrap_admin
│   │   │   └── migrations/     #   0001–0003 (история домена пользователей)
│   │   ├── recipes/            # апп "recipes": models + logic.py + cache.py + signals
│   │   │   ├── models.py       #   Tag, Ingredient, Recipe, RecipeIngredient
│   │   │   ├── logic.py        #   RecipesService и CatalogService (+presign)
│   │   │   ├── cache.py        #   ключи и инвалидация кэша каталога
│   │   │   └── signals.py      #   post_save/delete → инвалидация кэша
│   │   └── cart/               # апп "cart": models + logic.py
│   │       ├── models.py       #   UserRecipeLink (базовая), Favorite, ShoppingCart
│   │       └── logic.py        #   CartService: favorite, cart, download PDF
│   ├── tools/codegen/          # uv-workspace пакет dmr-codegen (см. §4)
│   ├── tests/                  # 143 теста: поведение, смоук, проверки границ
│   ├── scripts/                # codegen.py (запуск), bundle_spec.py, schema_check.py
│   ├── docker/garage/          # garage.toml, bootstrap.sh, Dockerfile.bootstrap
│   └── docker-compose.yml      # дев-стек: db, redis, garage, proxy, web(:8000)
├── frontend/                   # React 19 + TS strict + Vite + TanStack Query
│   └── src/
│       ├── api/                # client.ts (fetch + токен) и adapters/ (пути /api/v1/)
│       │   └── generated/types.ts  # из openapi-typescript — не изменять вручную
│       ├── di/                 # ports.ts, provider.tsx, QueryProvider, query-cache
│       ├── pages/ components/  # интерфейс
│       └── test/               # обвязка vitest (73 теста)
├── infra/
│   ├── docker-compose.yml      # прод-стек: nginx + SPA + gunicorn + pg + redis + garage
│   ├── .env.example            # прод-окружение (ключи — из логов garage-bootstrap)
│   └── README.md               # раздача статики админки в проде
├── docs/                       # этот файл и тематическая документация
└── data/ingredients.csv        # демо-справочник для seed_demo
```

## 4. Конвейер контракта

Спека — единственный источник истины. Производные файлы регенерируются;
ручные изменения производных файлов не допускаются и фиксируются проверками.

```mermaid
flowchart TD
    subgraph src["postman/specs/ — исходники (единственное место правок)"]
        ROOT["root.yaml<br/>info/tags/servers/securitySchemes"]
        PATHS["paths/*.yaml<br/>19 путей /api/v1/**"]
        SCHEMAS["schemas/*.yaml<br/>DTO"]
        PARAMS["parameters.yaml и responses.yaml"]
    end

    BUNDLER["scripts/bundle_spec.py<br/>слияние по фиксированной раскладке,<br/>переписывание $ref, проверки:<br/>циклы, URL-$ref, посторонние файлы"]
    BUNDLE["openapi.yaml — БАНДЛ<br/>коммитится, вывод байт-детерминирован"]

    ROOT --> BUNDLER
    PATHS --> BUNDLER
    SCHEMAS --> BUNDLER
    PARAMS --> BUNDLER
    BUNDLER --> BUNDLE

    BUNDLE --> CODEGEN["dmr-codegen<br/>(tools/codegen)"]
    BUNDLE --> FETYPE["openapi-typescript<br/>frontend: npm run gen:api"]
    BUNDLE --> VACUUM["vacuum lint<br/>.vacuum.yaml, порог 100/100"]
    BUNDLE --> POSTMAN["postman/collections/**"]

    INTROSPECT["интроспекция AST<br/>src/*/logic.py: классы с kw-only методами,<br/>имя метода = snake_case(operationId)"]
    INTROSPECT --> CODEGEN

    CODEGEN --> GEN["api/generated/ — 10 файлов:<br/>urls, controllers, contracts (DTO и 4 порта),<br/>schemas (msgspec), auth, actor, middleware,<br/>runtime, binary_protocol, webhooks"]
    FETYPE --> TYPES["frontend/src/api/generated/types.ts<br/>(gen:api добавляет prettier)"]

    GEN -.->|"повторная генерация без диффа"| CHECK1["CI backend.yml и codegen.yml:<br/>git diff --exit-code"]
    BUNDLE -.-> CHECK2["CI speclint.yml:<br/>bundle-check и vacuum"]
```

Правила контракта:

- **Версионирование** — через префикс URL: сейчас `/api/v1/`, несовместимые
  изменения → `/api/v2/` (предыдущая версия поддерживается до согласования
  сроков). `/api/docs/` — мета-уровень без версии.
- Ограничения генератора (allOf, patternProperties, несколько 2xx и т.п.) —
  **ошибка генерации с пояснением**, а не тихое игнорирование; те же
  ограничения дублируются правилами vacuum
  `no-unsupported-schema-keywords` и `no-complex-type-union`.
- Снапшот-тесты генератора (`tools/codegen/tests/goldens/`) фиксируют вывод
  байт-в-байт: изменение эмиттера без обновления снапшот-фикстур — красный PR.
  Фикстуры обновляются отдельно от правок кода, с пояснением причины.

## 5. Генератор (tools/codegen → dmr-codegen)

Отдельный uv-workspace пакет; три слоя, переносимые на другие проекты:

```mermaid
flowchart LR
    subgraph universal["universal/ — без Django, переносится как есть"]
        SPEC["spec.py<br/>чтение и резолв спеки"]
        PYMAP["pymap.py<br/>JSON Schema → типы Python<br/>+ msgspec.Meta"]
        STRUCTS["structs.py<br/>поля структур, Unset"]
        NAMING["naming.py<br/>operationId → snake_case"]
        RENDER["render.py<br/>CodegenConfig"]
        OUTPUT["output.py<br/>isort/ruff, атомарная запись"]
        INTRO["introspect.py<br/>AST сервисов"]
    end

    subgraph dmr["dmr/ — специфика django-modern-rest"]
        OPS["operations.py"]
        WIRING["wiring.py<br/>аргументы вызова по конвенции"]
        EMIT["emit_{schemas,contracts,<br/>controllers,urls,auth,<br/>binary,webhooks}.py"]
        ENGINE["engine.py<br/>build_artifacts/generate"]
        CLI["cli.py"]
    end

    subgraph fg["foodgram/ — привязка к проекту"]
        ENTRY["entry.py<br/>пути спеки и вывода, services_glob,<br/>модули транспортного слоя"]
    end

    SPEC --> OPS --> EMIT --> ENGINE --> CLI
    PYMAP --> EMIT
    STRUCTS --> EMIT
    NAMING --> OPS
    INTRO --> WIRING --> EMIT
    RENDER --> ENGINE
    ENTRY --> ENGINE
```

Связывание операции с кодом выполняется по конвенции (таблиц привязки нет):
в аппе должен существовать класс с методом `snake_case(operationId)` с
kw-only параметрами; имена параметров определяют источники значений —
`payload` ← тело запроса, `viewer`/`current_token` ← необязательная
аутентификация, `user` ← обязательная, остальные ← query/path. Неразрешённый
параметр — ошибка генерации с пояснением. **Порты сервисов генерируются**
из интроспекции (сейчас четыре: AuthUsers, Catalog, Recipes, Cart) —
протокол не расходится с логикой по построению. Собственные протоколы аппов
допускаются везде, кроме `api/generated/`.

Запуск: `uv run python -m scripts.codegen` (переходник) или консольные
команды `foodgram-codegen` / `dmr-codegen`. Признак согласованности —
повторный запуск не создаёт изменений в git.

## 6. Слои бэкенда и границы

```mermaid
flowchart TD
    subgraph api_app["апп api — транспорт (изолирован от БД и логики)"]
        CONTROLLERS["generated/controllers.py<br/>DMR-контроллеры"]
        CONTRACTS["generated/contracts.py<br/>DTO (msgspec) и порты"]
        GLUE["errors, token_auth,<br/>renderers, pagination"]
    end

    subgraph apps["доменные аппы — logic.py в каждом"]
        LOGIC_F["foodgram/logic.py<br/>AuthUsersService"]
        LOGIC_R["recipes/logic.py<br/>RecipesService и CatalogService"]
        LOGIC_C["cart/logic.py<br/>CartService"]
    end

    subgraph models_layer["модели"]
        M_F["foodgram/models.py<br/>User, AuthToken, Subscription"]
        M_R["recipes/models.py<br/>Tag, Ingredient, Recipe, RecipeIngredient"]
        M_C["cart/models.py<br/>UserRecipeLink → Favorite, ShoppingCart"]
    end

    INFRA["infra/: di.py (dishka),<br/>storage.py (S3), pdf.py, auth.py"]
    PORTS["infra/ports.py<br/>рукописные порты: ObjectStoragePort,<br/>ShoppingListPdfRendererPort"]

    CONTROLLERS -->|"только resolve(порт)"| CONTRACTS
    CONTROLLERS -->|resolve| INFRA
    LOGIC_F --> M_F
    LOGIC_R --> M_R
    LOGIC_R --> M_F
    LOGIC_C --> M_C
    LOGIC_C --> M_R
    LOGIC_F --> INFRA
    LOGIC_R --> INFRA
    PORTS --> INFRA
```

Обязательные правила (закреплены проверками):

| Правило | Что проверяет |
|---|---|
| `api/generated` не импортирует `*.models`, `*.logic`, `django.db` | `tools/codegen/tests/test_generated_isolation.py` (анализ импортов) |
| Контроллеры получают сервисы только через порты | та же проверка |
| Кросс-апп импорты **сервисов** запрещены (модели — разрешены) | ревью и конвенция |
| Методы `logic.py` — kw-only, сигнатуры согласованы со спекой | интроспекция генератора: несоответствие — ошибка генерации |
| Единственная точка api → models: `AuthToken` в `runtime.py` | перечислена явно в проверке изоляции |

## 7. Жизненный цикл запроса

```mermaid
sequenceDiagram
    participant C as Клиент (SPA/curl)
    participant N as nginx (прод)
    participant MW as цепочка middleware
    participant G as DMR-контроллер (generated)
    participant DI as dishka (infra/di)
    participant L as logic.py (сервис)
    participant DB as PostgreSQL

    C->>N: GET /api/v1/recipes/ (Authorization: Token abc…)
    N->>MW: прокси :8000
    Note over MW: cors → security → sessions →<br/>common → csrf → auth → messages →<br/>CurrentTokenMiddleware (generated)
    MW->>MW: find_user_by_token:<br/>SHA-256(raw) → запись AuthToken,<br/>истёк или неактивен → (None, None)
    MW->>G: request.auth_token и request.user
    G->>G: TokenAuth (required/optional):<br/>нет токена при required → 401,<br/>предъявлен недействительный → 401 (даже на optional)
    G->>G: разбор тела/query в DTO через msgspec<br/>(ограничения Meta из спеки, неверно → 400/422)
    G->>DI: RUNTIME.resolve(RecipesServicePort)
    DI->>L: RecipesService (scope APP)
    L->>DB: ORM: select_related/prefetch,<br/>Exists для is_favorited/is_in_shopping_cart
    DB-->>L: строки
    L-->>G: Paginated[RecipeOut] / DTO
    G-->>C: JSON (или raw: text/plain / PDF с Content-Disposition)
```

Ошибки не превращаются в 500: `DomainError` (400/401/403/404 с указанием
`loc`) возвращает ErrorModel; `OverflowError` (целое вне диапазона int64 в
query/path) и `DataError` (недопустимые байты в тексте) переводятся в
**400** — оба случая найдены прогонами schemathesis и обработаны
централизованно в `api/errors.py`.

## 8. Аутентификация

```mermaid
sequenceDiagram
    participant C as Клиент
    participant S as AuthUsersService (foodgram/logic.py)
    participant M as AuthToken (foodgram/models.py)
    participant DB as PostgreSQL

    C->>S: POST /api/v1/auth/token/login/ (email, password)
    S->>DB: пользователь по email, is_active, check_password (Argon2)
    S->>M: AuthToken.issue(user):<br/>raw = secrets.token_hex(32)<br/>key = SHA-256(raw) (в БД только хэш)<br/>expires_at = now + AUTH_TOKEN_TTL_DAYS (14 дней)
    S->>DB: удаление истёкших токенов пользователя
    S-->>C: 200 {auth_token: raw} — raw передаётся один раз

    Note over C,DB: в каждом запросе middleware ищет запись по SHA-256(raw)
    C->>C: истёкший токен = недействительный → 401 (нужен повторный вход)

    C->>S: POST /api/v1/auth/token/logout/ (токен)
    S->>DB: удаление текущего токена (остальные сессии продолжают действовать)
```

Принятые решения по токенам:

- **SHA-256 без соли для ключей токенов, Argon2 — только пароли.** Ключ
  токена — 256 бит случайных данных: SHA-256 не поддаётся подбору, а Argon2
  добавил бы около 43 мс × 2 вычисления на каждый запрос без выигрыша в
  безопасности.
- **Срок жизни фиксированный от момента выдачи** (не скользящий),
  `AUTH_TOKEN_TTL_DAYS` (переменная окружения, по умолчанию 14). Бессрочных
  токенов нет: `issue()` с явным `expires_at=None` завершается ошибкой.
- Истечение проверяется через `is_active` (паттерн эталонной модели dmr):
  `user.is_active and not is_expired`.

## 9. Внедрение зависимостей (dishka)

```mermaid
flowchart TD
    subgraph provider["AppProvider (infra/di.py, scope APP)"]
        S3["GarageS3Storage<br/>→ ObjectStoragePort"]
        PDF["FpdfShoppingListRenderer<br/>(шрифты — ресурсы бэкенда)<br/>→ ShoppingListPdfRendererPort"]
        AUTH["AuthUsersService(storage)"]
        CATALOG["CatalogService(storage)"]
        RECIPES["RecipesService(storage)"]
        CART["CartService(storage, pdf)"]
    end

    subgraph forwarding["фабрики-перенаправления: реализация → порт (генерированный)"]
        P1["AuthUsersServicePort"]
        P2["CatalogServicePort"]
        P3["RecipesServicePort"]
        P4["CartServicePort"]
    end

    AUTH --> P1
    CATALOG --> P2
    RECIPES --> P3
    CART --> P4

    CONTROLLERS["generated/controllers.py<br/>resolve(порт)"] --> P1 & P2 & P3 & P4
    TESTS["tests/di.py: замена на InMemoryStorage<br/>и InMemoryRedis (conftest)"] --> S3
```

Класс и порт разрешаются в один и тот же экземпляр (фабрика-перенаправление).
В тестах контейнер заменяется на тестовый для каждого теста (`conftest.py`).

## 10. Модель данных

```mermaid
erDiagram
    USER ||--o{ AUTHTOKEN : "токены"
    USER ||--o{ SUBSCRIPTION : "подписки (user)"
    USER ||--o{ SUBSCRIPTION : "подписки (author)"
    USER ||--o{ RECIPE : "author"
    USER ||--o{ USER_RECIPE_LINK : "избранное и корзина"
    RECIPE ||--o{ RECIPE_INGREDIENT : "состав"
    INGREDIENT ||--o{ RECIPE_INGREDIENT : "входит в"
    RECIPE }o--o{ TAG : "m2m recipe_tags"
    RECIPE ||--o{ USER_RECIPE_LINK : "в списках"

    USER {
        int id PK
        string email UK "логин"
        string username UK
        string first_name
        string last_name
        bool is_staff "админка"
        string password "Argon2"
    }
    AUTHTOKEN {
        string key PK "SHA-256(raw)"
        int user_id FK
        datetime created_at
        datetime expires_at "TTL 14 дней"
    }
    SUBSCRIPTION {
        int user_id FK "кто подписан"
        int author_id FK "на кого"
    }
    TAG {
        int id PK
        string name UK
        string slug UK
    }
    INGREDIENT {
        int id PK
        string name
        string measurement_unit
    }
    RECIPE {
        int id PK
        int author_id FK
        string name
        string image_key "ключ в Garage"
        string text
        int cooking_time
        datetime created_at
    }
    RECIPE_INGREDIENT {
        int recipe_id FK
        int ingredient_id FK
        int amount "не менее 1"
    }
    USER_RECIPE_LINK {
        int user_id FK
        int recipe_id FK
    }
    FAVORITE {
        int link_ptr_id PK "наследник UserRecipeLink"
    }
    SHOPPING_CART {
        int link_ptr_id PK "наследник UserRecipeLink"
    }
```

Имена таблиц: `foodgram_*` (домен пользователей — метка аппа сознательно
сохранена, чтобы не ломать историю миграций), `recipes_*`, `cart_*`.
Имена таблиц и записи `django_migrations` действительны на всех существующих
базах; ограничения в БД соответствуют моделям. Признаки
`is_favorited` / `is_in_shopping_cart` / `is_subscribed` вычисляются
`Exists`-подзапросами от текущего пользователя (без N+1).

## 11. Хранилище файлов (Garage/S3)

```mermaid
sequenceDiagram
    participant C as Клиент
    participant API as CatalogService (recipes/logic.py)
    participant G as GarageS3Storage (infra/storage.py)
    participant GAR as Garage :3900
    participant SPX as storage-proxy :3902

    C->>API: POST /api/v1/uploads/presign/ {purpose, content_type, size_bytes}
    API->>G: presign_put(key, content_type, expires=300)
    G-->>C: 200 {object_key, url} — подписанный URL SigV4
    C->>GAR: PUT файла напрямую (мимо Django)
    Note over GAR: ключ вида recipes/1/uuid.png или avatars/uuid.png
    C->>API: POST /api/v1/recipes/ {image_key: object_key, ...}
    API->>GAR: проверка ключа (чужой → 403, отсутствует → 400)
    Note over SPX: публичное чтение: nginx → s3_web<br/>Host: foodgram.web.garage
    C->>SPX: GET /foodgram/recipes/1/uuid.png
    Note over API,GAR: админка: presign_get — краткоживущий URL<br/>для миниатюры рецепта (не сохраняется)
```

Ключи не дают публичного доступа по умолчанию — чтение выполняется только
через storage-proxy с подменой Host. Аватар при замене намеренно не
удаляется из хранилища (старый объект остаётся).

## 12. Фронтенд

```mermaid
flowchart TD
    subgraph ui["слой интерфейса"]
        PAGES["pages/* (маршруты)"]
        COMP["components/* (+ *.module.scss)"]
    end

    subgraph di_layer["di/ — слой данных"]
        PORTS["ports.ts — типизированный контекст"]
        PROV["provider.tsx — React-провайдер"]
        CACHE["query-cache.ts — queryKeys,<br/>STALE-времена, обновление кэша"]
        QP["QueryProvider.tsx — makeQueryClient"]
    end

    subgraph api_layer["api/"]
        ADAPTERS["adapters/*.ts<br/>пути /api/v1/..."]
        CLIENT["client.ts — fetch,<br/>authToken (localStorage)"]
        TYPES["generated/types.ts<br/>← openapi-typescript"]
    end

    PAGES --> COMP
    PAGES --> PORTS
    COMP --> PORTS
    PORTS --> ADAPTERS
    ADAPTERS --> CLIENT
    ADAPTERS -.-> TYPES
    CLIENT -->|"/api/v1/**"| BACKEND["Backend"]
    QP --> CACHE
```

Стандарты: строгий tsconfig (`noUncheckedIndexedAccess`,
`exactOptionalPropertyTypes`), ESLint `strictTypeChecked` с
`--max-warnings 0`, без `any` и `@ts-ignore` в рукописном коде. Кэш
управляется централизованно через `query-cache.ts` (ключи и инвалидация
после мутаций).
