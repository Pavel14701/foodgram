# Архитектура Foodgram

Обзор устройства проекта и связей между частями. Диаграммы: Mermaid,
рендерятся непосредственно на GitHub. Специализированные разделы вынесены
в соседние документы:

- [BACKEND.md](BACKEND.md): устройство бэкенда: аппы, слои, модели, токены, ошибки, команды.
- [FRONTEND.md](FRONTEND.md): устройство фронтенда: слои данных, генерируемые типы, тесты.
- [TESTING.md](TESTING.md): стратегия тестирования и запуск всех проверок.
- [CI.md](CI.md): CI/CD: workflow, проверки, публикация образов.

Порядок чтения для нового разработчика:

1. [README](../README.md) - запуск проекта.
2. Этот файл - карта системы.
3. [Спека контракта](../postman/specs/root.yaml) - что умеет API.
4. [BACKEND.md](BACKEND.md) и [FRONTEND.md](FRONTEND.md) - по своему направлению.

## 1. Системный контекст

Один пользовательский процесс: браузер. SPA раздаёт nginx, вызовы API он же
проксирует на gunicorn. Файлы (изображения рецептов, аватары) хранятся в
Garage (S3-совместимое хранилище) и отдаются через отдельный публичный прокси.
Помимо веб-сервисов в стеке живут два фоновых воркера: `celery-worker`
(AVIF-конвертация картинок, §14) и `mail-worker` (исходящая почта, §13).

```mermaid
graph LR
    Browser["Браузер<br/>React 19 SPA"]

    subgraph prod["Прод-стек: infra/docker-compose.yml"]
        NGINX["nginx<br/>SPA + прокси /api/"]
        GUNI["gunicorn<br/>foodgram.wsgi"]
        PG[("PostgreSQL 16")]
        REDIS[("Redis 7<br/>кэш каталога и брокер")]
        GARAGE[("Garage v1.0.1<br/>S3-хранилище")]
        SPX["storage-proxy nginx<br/>публичные GET файлов"]
        BOOT["garage-bootstrap<br/>ключи и бакет, идемпотентный"]
    end

    Browser -->|http://localhost| NGINX
    NGINX -->|"SPA (статика)"| Browser
    NGINX -->|"/api/v1/** на :8000"| GUNI
    GUNI --> PG
    GUNI --> REDIS
    GUNI -->|"S3 API :3900"| GARAGE
    Browser -->|"presign-PUT файлов"| GARAGE
    Browser -->|"GET изображений :3902"| SPX
    SPX -->|"s3_web"| GARAGE
    BOOT -.->|"разовая инициализация"| GARAGE
```

Основной принцип проекта: **контракт опережает код**. `postman/specs/` -
единственный источник истины об API; транспорт бэкенда, типы фронтенда и
Postman-коллекция из него производятся, а не пишутся вручную.

## 2. Стек и причины выбора

| Технология | Почему выбрана | Какие альтернативы рассматривались |
|---|---|---|
| Django 6.1 | зрелый ORM с миграциями и ограничениями на уровне БД, готовая админка для операторов, экосистема; требования дипломного задания формулируются в терминах Django | самописный ASGI-сервис (пришлось бы писать миграции/админку/ORM вручную) |
| Django REST Framework | зрелый транспорт поверх Django: ViewSet'ы, сериализаторы с декларативной валидацией, аутентификация, пагинация, рендереры; транспорт генерируется из контракта своим кодогенератором, ограничения спеки проверяются сериализаторами на границе HTTP | django-modern-rest: транспорт без сериализаторов, но меньше материалов и стабильности; самописный ASGI-сервис (пришлось бы писать аутентификацию и разбор query вручную) |
| msgspec | типизированные доменные Out-структуры: сервисы возвращают структуры msgspec, транспорт сериализует их в JSON | pydantic (медленнее на горячем пути), ручная сборка dict (нет типов) |
| PostgreSQL 16 | реляционная модель с внешними ключами, ограничениями уникальности и транзакциями; предметная область «пользователи, рецепты, связки» реляционная по природе | SQLite (только разработка: нет клиент-серверной конкурентности), document-БД (связки many-to-many выражены хуже) |
| Redis 7 | простой кэш каталога тегов/ингредиентов с версионированием ключей, плюс брокер Celery | memcached (нет структур данных), кэш в памяти процесса (теряется при рестарте, не делится между воркерами) |
| Garage (S3) | самостоятельное S3-совместимое хранилище в одном бинарнике: presign-загрузка напрямую от клиента, не занимает Django | S3-облако (внешняя зависимость и расход), MinIO (тяжелее для дипломного стенда), файлы на диске Django (нет presign-модели) |
| React 19 + TypeScript strict | крупнейшая экосистема SPA, статическая типизация на уровне сборки | Vue/Svelte (меньше материалов по интеграции с генерируемыми типами), JavaScript без типов (нет контроля контракта на клиенте) |
| Vite | быстрый dev-сервер и сборка | webpack (медленнее и многословнее конфигурация) |
| TanStack Query | управление серверным состоянием: кэш, ретраи, инвалидация после мутаций | Redux/RTK Query (больше шаблонного состояния), чистый useEffect (ручное кэширование, гонки) |
| uv | единый менеджер зависимостей и workspace: кодогенератор живёт в том же репозитории как отдельный пакет | pip + requirements (нет lock/workspace), poetry (медленнее, workspace-механика слабее) |
| Sass | токены дизайн-системы (переменные, миксины) и модульные стили | Tailwind (другая модель, конфликтует с унаследованной вёрсткой шаблона), чистый CSS (нет переиспользования токенов) |
| fpdf2 + segno | лёгкая генерация PDF без системных зависимостей; segno: QR-коды ссылок рецептов в выгрузке (чистый Python, без Pillow) | weasyprint (тяжёлые системные зависимости), reportlab (сложнее API) |
| dishka | DI по протоколам: подмена реализации на InMemory в тестах без правок кода | ручная сборка зависимостей (нет единой точки подмены), django-injector (другой стиль, меньше контроля scope) |

Ключевое решение над стеком: **контракт-first**. Одна спека является
источником для транспортного кода бэкенда, типов фронтенда, линтера и
Postman-коллекции. Это устраняет целый класс ошибок «спека разошлась с
кодом» и делает версии API проверяемыми (см. [BACKEND.md §5](BACKEND.md#5-версионирование-api)).

## 3. Раскладка репозитория

```text
foodgram/
|-- postman/
|   |-- specs/                  # исходники контракта (изменяются только здесь)
|   |   |-- root.yaml           #   info, tags, servers, securitySchemes
|   |   |-- paths/*.yaml        #   7 тематических файлов путей (23 пути /api/v1/**)
|   |   |-- schemas/*.yaml      #   6 файлов схем DTO
|   |   |-- parameters.yaml     #   Page, Limit, UserId, RecipeId
|   |   |-- responses.yaml      #   типовые ответы ошибок (400/401/403/404/429)
|   |   `-- openapi.yaml        #   бандл - артефакт bundle_spec.py, коммитится
|   |-- collections/foodgram/   # Postman-коллекция (генерируется из спеки)
|   `-- clear_db.sh             # удаление тестовых пользователей
|-- backend/
|   |-- src/
|   |   |-- api/                # апп "api": транспортный слой контракта (без моделей)
|   |   |   |-- generated/      #   вывод кодогенератора - не изменять вручную:
|   |   |   |                   #   viewsets/ и serializers/ (по тегам спеки),
|   |   |   |                   #   urls.py, schemas.py, contracts.py, actor.py,
|   |   |   |                   #   auth.py, middleware.py, runtime.py,
|   |   |   |                   #   binary_protocol.py, webhooks.py, openapi.json
|   |   |   |-- views.py        #   ContractViewSet: auth-набор на операцию
|   |   |   |-- serialization.py#   StrictSerializer (строгий ввод), QuerySerializer,
|   |   |   |                   #   OutStructSerializer (UNSET не попадает в JSON)
|   |   |   |-- error_handler.py#   DRF-обработчик исключений -> ErrorModel
|   |   |   |-- errors.py       #   типы DomainError и конструкторы тела ошибок
|   |   |   |-- token_auth.py   #   TokenAuth (BaseAuthentication) required/optional
|   |   |   |-- pagination.py   #   Page/Paginated: конверт пагинации контракта
|   |   |   |-- docs.py         #   отдача сгенерированного openapi.json
|   |   |   |-- docs_access.py  #   staff-доступ к redoc/swagger/openapi.json в проде
|   |   |   |-- renderers.py    #   text/plain (raw-ответы) и заголовки PDF
|   |   |   |-- templates/api/  #   redoc.html и swagger.html (CDN)
|   |   |   `-- request.py      #   помощники акторов (required_user и т.п.)
|   |   |-- foodgram/           # корневой апп: настройки проекта и домен пользователей
|   |   |   |-- settings.py     #   INSTALLED_APPS, middleware, кэш, S3, БД, почта
|   |   |   |-- urls.py         #   admin/, api.generated.urls, /api/docs/ (staff)
|   |   |   |-- models.py       #   User, AuthToken, Subscription, EmailToken
|   |   |   |-- logic.py        #   AuthUsersService - фасад кодогена (см. §6)
|   |   |   |-- admin.py        #   UserAdmin, SubscriptionAdmin (только чтение)
|   |   |   |-- domain/         #   constants.py, tokens.py (хэш и генерация ключей)
|   |   |   |-- repositories/   #   tokens.py (AuthToken), email_tokens.py (EmailToken)
|   |   |   |-- services/       #   authentication.py, profiles.py, subscriptions.py
|   |   |   |-- presentation/   #   dto.py (карточки пользователя)
|   |   |   |-- infra/          #   di.py (dishka), storage/, pdf/, mailer/, ports.py
|   |   |   |-- seeding/        #   сидирование демо-данных (см. BACKEND.md)
|   |   |   |-- management/     #   seed_demo, clear_catalog_cache,
|   |   |   |                   #   purge_expired_tokens, bootstrap_admin
|   |   |   `-- migrations/     #   0001-0004 (история домена пользователей)
|   |   |-- recipes/            # апп "recipes": каталог и рецепты, слои (см. §6)
|   |   |   |-- models.py       #   Tag, Ingredient, Recipe, RecipeIngredient,
|   |   |   |                   #   RecipeBlock, RecipeGalleryItem
|   |   |   |-- logic.py        #   RecipesService и CatalogService - фасады кодогена
|   |   |   |-- domain/         #   constants.py, blocks.py (kind/layout, превью),
|   |   |   |                   #   slugs.py (транслит)
|   |   |   |-- repositories/   #   queries.py (лента), cache.py, slugs.py (уникальность)
|   |   |   |-- services/       #   writes.py, catalog.py, uploads.py, ingredients.py,
|   |   |   |                   #   blocks.py (валидация/сохранение блоков)
|   |   |   |-- presentation/   #   dto.py (сборка Out-схем, общая с cart)
|   |   |   |-- signals.py      #   post_save/delete -> инвалидация кэша
|   |   |   `-- migrations/     #   0001-0006
|   |   |-- cart/               # апп "cart": избранное и список покупок, слои (см. §6)
|   |   |   |-- models.py       #   UserRecipeLink (базовая), Favorite, ShoppingCart
|   |   |   |-- logic.py        #   CartService: favorite, cart, download PDF
|   |   |   |-- domain/         #   aggregation.py (сводка списка покупок)
|   |   |   |-- repositories/   #   queries.py (содержимое корзины), links.py (связки)
|   |   |   `-- presentation/   #   dto.py (RecipeOut эндпоинтов cart)
|   |   |-- mailings/           # апп "mailings": исходящая почта (см. §13)
|   |   |   |-- models.py       #   OutboxLetter, Newsletter, DigestRun
|   |   |   |-- domain/         #   links.py, unsubscribe.py, schedule.py,
|   |   |   |                   #   policy.py, mask.py
|   |   |   |-- services/       #   outbox.py (воркер), bulk.py, newsletter.py,
|   |   |   |                   #   digest.py, letters.py (рендер шаблонов)
|   |   |   |-- infra/          #   TransactionalOutbox - адаптер порта OutboxPort
|   |   |   |-- admin.py        #   очередь писем и админские рассылки
|   |   |   |-- templates/      #   шаблоны писем {kind}_{subject,txt,html}
|   |   |   |-- management/     #   send_outbox, send_digest
|   |   |   `-- migrations/     #   0001-0003
|   |   `-- media/              # апп "media": AVIF-конвертация (см. §14), без моделей
|   |       |-- tasks.py        #   Celery-задачи (воркер celery-worker)
|   |       |-- domain/         #   avif.py: чистые правила (ключи, размеры)
|   |       |-- services/       #   converter.py, registry.py, enqueue.py
|   |-- tools/codegen/          # uv-workspace пакет contract-codegen (см. §5)
|   |-- tests/                  # 593 теста по слоям: unit/ api/ db/ contract/
|   |                           #   infra/ seed/ (+ support/ - помощники)
|   |-- scripts/                # codegen.py (запуск), bundle_spec.py, schema_check.py
|   |-- docker/garage/          # garage.toml, bootstrap.sh, Dockerfile.bootstrap
|   `-- docker-compose.yml      # дев-стек: db, redis, garage, proxy, web(:8000),
|                               #   celery-worker, mail-worker
|-- frontend/                   # React 19 + TS strict + Vite + TanStack Query
|   `-- src/
|       |-- api/                # client.ts (fetch + токен) и adapters/ (пути /api/v1/)
|       |   `-- generated/types.ts  # из openapi-typescript - не изменять вручную
|       |-- di/                 # ports.ts, provider.tsx, QueryProvider, query-cache
|       |-- pages/ components/  # интерфейс
|       `-- test/               # обвязка vitest (418 тестов)
|-- infra/
|   |-- docker-compose.yml      # прод-стек: nginx + SPA + gunicorn + pg + redis +
|   |                           #   garage + storage-proxy + celery-worker + mail-worker
|   |-- .env.example            # прод-окружение (ключи S3 выписывает garage-bootstrap)
|   `-- README.md               # воркеры, почта, статика админки в проде
|-- docs/                       # этот файл и тематическая документация
`-- data/ingredients.csv        # демо-справочник для seed_demo
```

## 4. Контракт: от исходников к производным файлам

Спека - единственный источник истины. Производные файлы регенерируются;
ручные изменения производных файлов не допускаются и фиксируются проверками.

```mermaid
flowchart TD
    subgraph src["postman/specs/ - исходники (единственное место правок)"]
        ROOT["root.yaml<br/>info/tags/servers/securitySchemes"]
        PATHS["paths/*.yaml<br/>23 пути /api/v1/**"]
        SCHEMAS["schemas/*.yaml<br/>DTO"]
        PARAMS["parameters.yaml и responses.yaml"]
    end

    BUNDLER["scripts/bundle_spec.py<br/>слияние по фиксированной раскладке,<br/>переписывание $ref, проверки:<br/>циклы, URL-$ref, посторонние файлы"]
    BUNDLE["openapi.yaml - бандл<br/>коммитится, вывод байт-детерминирован"]

    ROOT --> BUNDLER
    PATHS --> BUNDLER
    SCHEMAS --> BUNDLER
    PARAMS --> BUNDLER
    BUNDLER --> BUNDLE

    BUNDLE --> CODEGEN["contract-codegen<br/>(tools/codegen)"]
    BUNDLE --> FETYPE["openapi-typescript<br/>frontend: npm run gen:api"]
    BUNDLE --> VACUUM["vacuum lint<br/>.vacuum.yaml: ошибки блокируют"]
    BUNDLE --> POSTMAN["scripts.postman_collection<br/>postman/collections/foodgram"]

    INTROSPECT["интроспекция AST<br/>src/*/logic.py: классы с kw-only методами,<br/>имя метода = snake_case(operationId)"]
    INTROSPECT --> CODEGEN

    CODEGEN --> GEN["api/generated/ - 26 python-файлов:<br/>urls (DRF SimpleRouter), viewsets/ и<br/>serializers/ (по тегам спеки), contracts<br/>(Command/Out-структуры и 4 порта), schemas<br/>(msgspec), actor, auth, middleware, runtime,<br/>binary_protocol, webhooks, openapi.json"]
    FETYPE --> TYPES["frontend/src/api/generated/types.ts<br/>(gen:api добавляет prettier)"]

    GEN -.->|"повторная генерация без диффа"| CHECK1["CI backend.yml и codegen.yml:<br/>git diff --exit-code"]
    BUNDLE -.-> CHECK2["CI speclint.yml:<br/>bundle-check и vacuum"]
```

Правила контракта:

- **Версионирование** - через префикс URL: сейчас `/api/v1/`, несовместимые
  изменения получают `/api/v2/` (предыдущая версия поддерживается до
  согласования сроков). `/api/docs/` - мета-уровень без версии.
- Ограничения генератора (allOf, patternProperties, несколько 2xx и т.п.) -
  **ошибка генерации с пояснением**, а не тихое игнорирование; те же
  ограничения дублируются правилами vacuum
  `no-unsupported-schema-keywords` и `no-complex-type-union`.
- Снапшот-тесты генератора (`tools/codegen/tests/goldens/`) фиксируют вывод
  байт-в-байт: изменение эмиттера без обновления снапшот-фикстур ломает тест.
  Фикстуры обновляются отдельно от правок кода, с пояснением причины.

## 5. Генератор (tools/codegen, пакет contract-codegen)

Отдельный uv-workspace пакет; три слоя, переносимые на другие проекты:

```mermaid
flowchart LR
    subgraph universal["universal/ - без Django, переносится как есть"]
        SPEC["spec.py<br/>чтение и резолв спеки"]
        PYMAP["pymap.py<br/>JSON Schema -> типы Python<br/>+ msgspec.Meta"]
        STRUCTS["structs.py<br/>поля структур, Unset"]
        NAMING["naming.py<br/>operationId -> snake_case"]
        RENDER["render.py<br/>CodegenConfig"]
        OUTPUT["output.py<br/>isort/ruff, атомарная запись"]
        INTRO["introspect.py<br/>AST сервисов"]
    end

    subgraph drf["drf/ - специфика Django REST Framework"]
        OPS["operations.py"]
        WIRING["wiring.py<br/>аргументы вызова по конвенции"]
        EMIT["emit_{contracts,serializers,<br/>viewsets,urls,auth,binary,<br/>docs,templates,webhooks}.py"]
        ENGINE["engine.py<br/>build_artifacts/generate"]
        CLI["cli.py"]
    end

    subgraph fg["foodgram/ - привязка к проекту"]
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
kw-only параметрами; имена параметров определяют источники значений:
`command` - все поля тела, query и path операции сразу, `payload` - только
тело запроса, `actor` - субъект по auth-режиму операции,
`user`/`viewer`/`current_token` - явные акторы, остальные - query/path.
Неразрешённый параметр - ошибка генерации с пояснением. **Порты сервисов
генерируются** из интроспекции (сейчас четыре: AuthUsers, Catalog,
Recipes, Cart): протокол не расходится с логикой по построению.
Собственные протоколы аппов допускаются везде, кроме `api/generated/`.

Запуск: `uv run python -m scripts.codegen` (переходник) или консольная
команда `contract-codegen`. Признак согласованности: повторный запуск
не создаёт изменений в git.

## 6. Слои бэкенда и границы

Каждый доменный апп (`recipes`, `cart`, `foodgram`) разложен по слоям
одинаково; на корне аппа остаётся только каркас Django и фасад для
кодогенератора:

```text
<app>/
  logic.py          # сценарии-фасады на месте: их по AST сканирует кодген
  models.py admin.py apps.py signals.py migrations/   # каркас Django
  domain/           # чистые правила: без БД, storage, HTTP
  repositories/     # только доступ к данным (ORM, кэш)
  services/         # сценарии с БД/storage/ошибками; используют domain и repositories
  presentation/     # мапперы моделей в схемы API (dto)
```

Наполнение слоёв по аппам:

| Апп | domain | repositories | services | presentation |
|---|---|---|---|---|
| `recipes` | `constants.py`, `blocks.py` (правила kind/layout, превью), `slugs.py` (транслит) | `queries.py` (лента), `cache.py` (ключи/инвалидация), `slugs.py` (уникальность slug'а) | `writes.py`, `catalog.py`, `uploads.py`, `ingredients.py`, `blocks.py` (валидация/сохранение блоков) | `dto.py` (Out-схемы, общие с cart) |
| `cart` | `aggregation.py` (сводка списка покупок) | `queries.py` (содержимое корзины), `links.py` (Favorite/ShoppingCart) | - (сценарии в фасаде `logic.py`) | `dto.py` |
| `foodgram` | `constants.py` (сообщения/namespace), `tokens.py` (SHA-256 ключей, генерация) | `tokens.py` (AuthToken), `email_tokens.py` (одноразовые ссылки писем) | `authentication.py`, `profiles.py`, `subscriptions.py` | `dto.py` |
| `mailings` | `links.py` (маршруты писем), `unsubscribe.py`, `schedule.py`, `policy.py` (допуск получателя), `mask.py` | - (доступ к данным в `repositories/outbox.py`) | `outbox.py`, `bulk.py`, `newsletter.py`, `digest.py`, `letters.py` | - |
| `media` | `avif.py` (ключи, размеры, блокировка) | - | `converter.py` (тело задачи), `registry.py` (метки моделей), `enqueue.py` | - |

`mailings` и `media` - аппы без слоёной структуры домена: у первого
сценарии в `services/` плюс чистый домен политик, у второго - только
чистые правила и тело Celery-задачи. Фасадов для кодогенератора у них нет.

Правило направлений импортов:

```text
presentation -> services -> repositories -> models
services -> domain (репозитории могут возвращать/принимать доменные структуры)
domain -> только api.errors (общий контракт ошибок)
```

- **domain** ни от кого не зависит (кроме `api.errors`): чистые
  правила; модели импортировать нельзя (cart/aggregation и
  recipes/domain/blocks типизируют строки моделей структурными
  протоколами/TYPE_CHECKING-импортами, без рантайм-импорта);
- **presentation -> services -> repositories -> models**: слои обращаются
  только «вниз»; `api.errors` и `api.generated.*` считаются общим
  контрактом: их импортируют services/presentation/domain;
- **`logic.py` - фасады для кодогена**: `RecipesService`/`CatalogService`
  (`recipes`), `CartService` (`cart`), `AuthUsersService` (`foodgram`);
  публичные сигнатуры и конструкторы фиксированы (AST-скан
  `src/*/logic.py`, см. §4-5), классы только DI + делегирование слоям;
- **`api/` - каркас** транспорта: viewsets/сериализаторы/ошибки/throttle
  без доменной логики;
- **`foodgram/infra` и `foodgram/seeding` - инфраструктура**: dishka-DI,
  storage/PDF/mailer-адаптеры (с портами), сидирование - вне слоёв домена;
  каркас проекта (`settings.py`, `urls.py`, `wsgi.py`) на корне
  foodgram;
- **модели - терминальный слой**: `recipes/models.py` импортирует
  правила kind/layout из `recipes/domain/blocks.py` (единый источник
  констант choices), `foodgram/models.py` делегирует жизненный цикл
  AuthToken в `repositories/tokens.py`.

```mermaid
flowchart TD
    subgraph api_app["апп api - транспорт (изолирован от БД и логики)"]
        VIEWSETS["generated/viewsets/*.py<br/>DRF ViewSet'ы по тегам спеки"]
        SERIALIZERS["generated/serializers/*.py<br/>ввод (StrictSerializer -> to_struct)<br/>и вывод Out-структур"]
        CONTRACTS["generated/contracts.py<br/>Command/Out-структуры (msgspec) и порты"]
        GLUE["views.ContractViewSet, error_handler,<br/>token_auth, renderers, pagination"]
    end

    subgraph facades["фасады кодогена - logic.py каждого аппа"]
        LOGIC_F["foodgram/logic.py<br/>AuthUsersService"]
        LOGIC_R["recipes/logic.py<br/>RecipesService, CatalogService"]
        LOGIC_C["cart/logic.py<br/>CartService"]
    end

    subgraph layers["слои доменных аппов"]
        PRES["presentation/<br/>dto: Model -> Out"]
        SERV["services/<br/>сценарии: БД/storage/ошибки"]
        REPO["repositories/<br/>ORM-выборки, кэш"]
        DOM["domain/<br/>чистые правила"]
    end

    MODELS["models.py + migrations/<br/>каждого аппа"]
    INFRA["foodgram/infra/: di.py (dishka),<br/>storage/, pdf/, mailer/, ports.py"]

    VIEWSETS -->|"сериализаторы: is_valid -> to_struct"| SERIALIZERS
    VIEWSETS -->|"только resolve(порт)"| CONTRACTS
    VIEWSETS -->|resolve| INFRA
    LOGIC_F --> SERV
    LOGIC_R --> SERV
    LOGIC_R --> PRES
    LOGIC_C --> PRES
    LOGIC_C --> REPO
    LOGIC_C --> DOM
    PRES --> SERV
    SERV --> REPO
    SERV --> DOM
    REPO --> MODELS
    LOGIC_F --> INFRA
    SERV --> INFRA
```

Обязательные правила (закреплены проверками):

| Правило | Что проверяет |
|---|---|
| `api/generated` не импортирует `*.models`, `*.logic`, `django.db` | `tools/codegen/tests/test_generated_isolation.py` (анализ импортов) |
| ViewSet'ы получают сервисы только через порты | та же проверка |
| Кросс-апп импорты **сервисов** запрещены (модели разрешены) | ревью и конвенция |
| Методы `logic.py` kw-only, сигнатуры согласованы со спекой | интроспекция генератора: несоответствие - ошибка генерации |
| Единственная точка api -> models: `AuthToken` в `token_auth.py` | перечислена явно в проверке изоляции |
| Маркер теста = каталог слоя (`tests/unit` -> `pytest.mark.unit` и т.д.) | `pytest_collection_modifyitems` в `tests/conftest.py` |
| Модули слоёв под строгим pyright и мутационным прогоном | перечни в `pyproject.toml [tool.pyright]` и `setup.cfg [mutmut]`; перечень mutmut шире: плюс wiring/operations/pymap генератора |

## 7. Жизненный цикл запроса

```mermaid
sequenceDiagram
    participant C as Клиент (SPA/curl)
    participant N as nginx (прод)
    participant MW as цепочка middleware
    participant G as DRF ViewSet (generated)
    participant DI as dishka (infra/di)
    participant L as logic.py (сервис)
    participant DB as PostgreSQL

    C->>N: GET /api/v1/recipes/ (Authorization: Token abc...)
    N->>MW: прокси :8000
    Note over MW: cors -> security -> sessions -><br/>common -> csrf -> auth -> messages -><br/>CurrentTokenMiddleware (generated)
    MW->>MW: find_user_by_token:<br/>SHA-256(raw) -> запись AuthToken,<br/>истёк или неактивен -> (None, None)
    MW->>G: request.auth_token и request.user
    G->>G: TokenAuth (required/optional):<br/>нет токена при required -> 401,<br/>предъявлен недействительный -> 401 (даже на optional)
    G->>G: разбор query/tела сериализатором контракта<br/>(сгенерированный ListRecipesQuerySerializer,<br/>неверное значение -> 400)
    G->>G: to_struct() -> ListRecipesCommand (msgspec)
    G->>DI: RUNTIME.resolve(RecipesServicePort)
    DI->>L: RecipesService (scope APP)
    L->>DB: ORM: select_related/prefetch,<br/>Exists для is_favorited/is_in_shopping_cart
    DB-->>L: строки
    L-->>G: Paginated[RecipeListOut] / Out-структура
    G-->>C: JSON (или raw: text/plain / PDF с Content-Disposition)
```

Ошибки не превращаются в 500: `DomainError` (400/401/403/404 с указанием
`loc`) возвращает ErrorModel; `OverflowError` (целое вне диапазона int64 в
query/path) и `DataError` (недопустимые байты в тексте) переводятся в
**400** - оба случая найдены прогонами schemathesis и обработаны
централизованно в `api/error_handler.py`.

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
    S-->>C: 200 {auth_token: raw}, raw передаётся один раз

    Note over C,DB: в каждом запросе middleware ищет запись по SHA-256(raw)
    C->>C: истёкший токен = недействительный -> 401 (нужен повторный вход)

    C->>S: POST /api/v1/auth/token/logout/ (токен)
    S->>DB: удаление текущего токена (остальные сессии продолжают действовать)
```

Принятые решения по токенам:

- **SHA-256 без соли для ключей токенов, Argon2 только для паролей.** Ключ
  токена - 256 бит случайных данных: SHA-256 не поддаётся подбору, а Argon2
  добавил бы примерно 43 мс x 2 вычисления на каждый запрос без выигрыша в
  безопасности.
- **Срок жизни фиксированный от момента выдачи** (не скользящий),
  `AUTH_TOKEN_TTL_DAYS` (переменная окружения, по умолчанию 14). Бессрочных
  токенов нет: `issue()` с явным `expires_at=None` завершается ошибкой.
- Истечение проверяется через `is_active` (классический паттерн
  эталонной token-модели): `user.is_active and not is_expired`.

## 9. Внедрение зависимостей (dishka)

```mermaid
flowchart TD
    subgraph provider["AppProvider (infra/di.py, scope APP)"]
        S3["GarageS3Storage<br/>-> ObjectStoragePort"]
        PDF["FpdfShoppingListRenderer<br/>(шрифты - ресурсы бэкенда)<br/>-> ShoppingListPdfRendererPort"]
        AUTH["AuthUsersService(storage)"]
        CATALOG["CatalogService(storage)"]
        RECIPES["RecipesService(storage)"]
        CART["CartService(storage, pdf)"]
    end

    subgraph forwarding["фабрики-перенаправления: реализация -> порт (генерированный)"]
        P1["AuthUsersServicePort"]
        P2["CatalogServicePort"]
        P3["RecipesServicePort"]
        P4["CartServicePort"]
    end

    AUTH --> P1
    CATALOG --> P2
    RECIPES --> P3
    CART --> P4

    VIEWSETS["generated/viewsets/*.py<br/>resolve(порт)"] --> P1 & P2 & P3 & P4
    TESTS["tests/support/di.py: замена на InMemoryStorage<br/>и InMemoryRedis (conftest)"] --> S3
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
    RECIPE ||--o{ RECIPE_BLOCK : "шаги"
    RECIPE_BLOCK ||--o{ RECIPE_GALLERY_ITEM : "фото галереи"
    RECIPE ||--o{ USER_RECIPE_LINK : "в списках"

    USER {
        int id PK
        string email UK "логин"
        string username UK
        string first_name
        string last_name
        string avatar_key "ключ в Garage"
        bool mailouts_enabled "согласие на рассылки"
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
        uuid group "взаимозаменяемые"
    }
    RECIPE_BLOCK {
        int id PK
        int recipe_id FK
        string kind "text/image/video/video_link/gallery"
        string layout "вариант показа"
    }
    RECIPE_GALLERY_ITEM {
        int id PK
        int block_id FK
        string object_key "ключ в Garage"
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

Имена таблиц: `foodgram_*` (домен пользователей - метка аппа сознательно
сохранена, чтобы не ломать историю миграций), `recipes_*`, `cart_*`,
`mailings_*` (OutboxLetter, Newsletter, DigestRun; письма адресованы
email-строкой, ссылок на User нет). Имена таблиц и записи
`django_migrations` действительны на всех существующих базах; ограничения
в БД соответствуют моделям. Признаки `is_favorited` /
`is_in_shopping_cart` / `is_subscribed` вычисляются `Exists`-подзапросами
от текущего пользователя (без N+1).

## 11. Хранилище файлов (Garage/S3)

```mermaid
sequenceDiagram
    participant C as Клиент
    participant API as CatalogService (recipes/logic.py)
    participant G as GarageS3Storage (infra/storage/)
    participant GAR as Garage :3900
    participant SPX as storage-proxy :3902

    C->>API: POST /api/v1/uploads/presign/ {purpose, content_type, size_bytes}
    API->>G: presign_put(key, content_type, expires=300)
    G-->>C: 200 {object_key, url}, подписанный URL SigV4
    C->>GAR: PUT файла напрямую (мимо Django)
    Note over GAR: ключ вида recipes/1/uuid.png или avatars/uuid.png
    C->>API: POST /api/v1/recipes/ {image_key: object_key, ...}
    API->>GAR: проверка ключа (чужой -> 403, отсутствует -> 400)
    Note over SPX: публичное чтение: nginx -> s3_web<br/>Host: foodgram.web.garage
    C->>SPX: GET /foodgram/recipes/1/uuid.png
    Note over API,GAR: админка: presign_get - краткоживущий URL<br/>для миниатюры рецепта (не сохраняется)
```

Ключи не дают публичного доступа по умолчанию: чтение выполняется только
через storage-proxy с подменой Host. Аватар при замене намеренно не
удаляется из хранилища (старый объект остаётся); при сбросе аватара
объект удаляется после коммита (`delete_avatar`).

## 12. Фронтенд

```mermaid
flowchart TD
    subgraph ui["слой интерфейса"]
        PAGES["pages/* (маршруты)"]
        COMP["components/* (+ *.module.scss)"]
    end

    subgraph di_layer["di/ - слой данных"]
        PORTS["ports.ts - типизированный контекст"]
        PROV["provider.tsx - React-провайдер"]
        CACHE["query-cache.ts - queryKeys,<br/>STALE-времена, обновление кэша"]
        QP["QueryProvider.tsx - makeQueryClient"]
    end

    subgraph api_layer["api/"]
        ADAPTERS["adapters/*.ts<br/>пути /api/v1/..."]
        CLIENT["client.ts - fetch,<br/>authToken (localStorage)"]
        TYPES["generated/types.ts<br/>(openapi-typescript)"]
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

## 13. Исходящая почта (transactional outbox)

Письма не отправляются в момент HTTP-запроса: доменное действие пишет
строку письма в outbox в той же транзакции, отдельный воркер отправляет
их через SMTP. Откат изменения - письмо не появляется; падение SMTP -
письмо не теряется (повтор по бэкоффу).

```mermaid
flowchart TD
    subgraph api["HTTP-запрос (web)"]
        ACT["доменное действие:<br/>register_user / reset_password /<br/>resend_email_confirm"]
        TOK["EmailToken: сырой ключ попадает<br/>только в ссылку письма,<br/>в БД SHA-256 (repositories/email_tokens.py)"]
        OUTBOX["OutboxLetter (mailings/models.py):<br/>to_email, kind, subject,<br/>body_text, body_html, status"]
        TX["transaction.atomic"]

        ACT --> TOK
        ACT -->|"enqueue_email (порт OutboxPort,<br/>адаптер mailings.infra.TransactionalOutbox)"| OUTBOX
        TX -.-> ACT
        TX -.-> OUTBOX
    end

    WORKER["mail-worker: manage.py send_outbox --loop --interval 30<br/>(mailings/services/outbox.py: process_outbox_once)"]
    SMTP["Mailer (foodgram/infra/mailer):<br/>EMAIL_HOST задан -> DjangoMailer (SMTP)<br/>иначе -> console (лог контейнера, dev)"]

    OUTBOX -->|"due_batch: select_for_update(skip_locked),<br/>пачка MAIL_OUTBOX_BATCH"| WORKER
    WORKER -->|"ok: mark_sent"| OUTBOX
    WORKER -->|"ошибка: mark_failed, бэкофф<br/>1, 2, 4 ... 60 мин, после MAIL_OUTBOX_MAX_ATTEMPTS -> failed"| OUTBOX
    WORKER --> SMTP
```

Шаблоны писем - Django-шаблоны
`backend/src/mailings/templates/mailings/email/`
(`{kind}_{subject.txt,body.txt,body.html}`), рендер при постановке
в очередь (`mailings/services/letters.py`), воркер отправляет готовые
тексты. Ссылки писем ведут на фронтовые маршруты (`mailings/domain/
links.py`): `{BASE_URL}/email-confirm?token=...`,
`{BASE_URL}/reset-password/confirm?token=...`,
`{BASE_URL}/unsubscribe?token=...`. Токен отписки - подписанное значение
без срока (`mailings/domain/unsubscribe.py`, salt
`mailings_unsubscribe`). Транзакционные письма (подтверждение, сброс)
идут независимо от согласия на рассылки. Застрявшие письма повторно
ставятся в очередь action'ом «Повторить» в админке (`mailings/admin.py`).

Транспорт писем настроен через `MAILERS` (Django 6.1, «Migrating
email to mailers»): задан `EMAIL_HOST` - SMTP-бэкенд, не задан -
console; env-переменные остались `EMAIL_*` и наполняют OPTIONS
(`settings.py`). Ошибки SMTP в логах и `last_error` маскируют
email-адреса и обрезаны до 500 символов
(`mailings/domain/mask.py`).

### 13.1. Массовые рассылки (new_recipe / newsletter / digest)

Массовые письма проходят единую обработку
(`mailings/services/bulk.py`): кандидат - `MassRecipient` (порт
`OutboxPort`, поля политики при нём) - проверяется политикой
`mailings.domain.policy.recipient_allows` (email подтверждён +
согласие `mailouts_enabled` + активный аккаунт), рендерится шаблон
kind'а с персональным токеном отписки в футере и заголовками
`List-Unsubscribe`/`List-Unsubscribe-Post` (RFC 8058, Letter.
with_unsubscribe), строки создаются `bulk_create` пачками по 500
в той же транзакции, что и событие. Приложения foodgram/recipes не
импортируют сервисы mailings - только порт `OutboxPort`
(`foodgram.infra.ports`), адаптер - `mailings.infra.outbox`.

1. **Новый рецепт** (`new_recipe`): явный вызов из API-создания
   (`recipes/services/writes.py::create_recipe`; сигналов нет, сиды
   письмо не шлют). Кандидаты - подписчики автора (кроме самого
   автора); в письме имя автора, название, ссылка
   `{BASE_URL}/recipes/{id}/` и необязательная обложка (только URL).
   `RecipesService` получает `OutboxPort` конструктором (DI:
   `foodgram.infra.di`), сигнатуры контрактных методов не меняются.
2. **Админская рассылка** (`newsletter`): модель `mailings.Newsletter`
   (subject, body_text, sent_at, recipients_count); в админке - форма
   создания и action «Разослать» (`mailings/services/newsletter.py`):
   письма всем пользователям по политике, фиксация sent_at/
   recipients_count под `select_for_update` (идемпотентно: повторный
   запуск ничего не шлёт), отчёт в message_user. HTML - абзацы текста
   в фирменном шаблоне (без markdown).
3. **Дайджест** (`digest`): в цикле воркера `send_outbox --loop`
   каждый проход проверяет расписание (`mailings/domain/schedule.py`):
   env `DIGEST_ENABLED` (по умолчанию true), `DIGEST_WEEKDAY`
   (0 - понедельник, 6 - воскресенье), `DIGEST_HOUR` (10) в
   `settings.TIME_ZONE`; окно - последние 7 дней, максимум 12 рецептов
   в письме («и ещё N» + ссылка `{BASE_URL}/recipes`). Идемпотентность
   периода - модель `mailings.DigestRun` (уникальный ключ
   «YYYY-MM-DD»): письмо ставится только если за окно есть новые
   рецепты, пустой период фиксируется записью с `enqueued=0`. Ручной
   запуск на проде - `manage.py send_digest --force` (расписание
   игнорирует, идемпотентность периода соблюдает). Воркер переживает
   исключение прохода (БД недоступна и т.п.): лог + пауза + продолжение.
   `send_outbox --once` только отправляет очередь.

## 14. Обработка медиа: AVIF-конвертация (приложение media)

Картинки (аватары, обложки, image-блоки, элементы галерей) хранятся в
Garage в оригинальном формате (клиент PUT'ит файл по presigned URL), а
конвертацию в AVIF делает бэкенд - асинхронно, силами Celery-воркера:
каждый раз конвертировать на клиенте и передавать большие файлы туда и
обратно дорого по памяти и трафику. URL объекта после конвертации меняет
расширение на `.avif`; оригинал удаляется с отсрочкой (grace примерно
10 минут), чтобы клиенты, успевшие прочитать старый URL, не получили 404.

```mermaid
flowchart TD
    subgraph api["HTTP-запрос (web)"]
        PUT["PUT оригинала в Garage по presigned URL<br/>(мимо Django)"]
        BIND["привязка ключа в БД:<br/>update_avatar / create_recipe / PATCH /<br/>save_blocks / сиды"]
        ENQ["enqueue_avif (media.services.enqueue):<br/>transaction.on_commit -> convert_to_avif.delay"]
        TX["transaction.atomic"]

        PUT --> BIND
        BIND --> ENQ
        TX -.-> BIND
    end

    BROKER[("Redis db /1 - брокер<br/>(CELERY_BROKER_URL; кэш Django - db /0)")]
    WORKER["celery-worker:<br/>convert_to_avif (media/tasks.py)<br/>-> run_conversion (media/services/converter.py)"]

    ENQ -->|task_ignore_result,<br/>acks_late, prefetch 1| BROKER
    BROKER --> WORKER

    subgraph pipeline["Тело задачи (идемпотентно)"]
        GUARD["проверки: ключ уже .avif -> выход;<br/>строка не ссылается на ключ -> выход;<br/>Redis-блокировка media:avif:{key} занята -> выход;<br/>content-type не image/* -> выход;<br/>анимация -> выход"]
        HEAD["head_object -> content-type"]
        GET["get_object -> байты оригинала"]
        PILLOW["Pillow (libavif в wheel'е):<br/>exif_transpose -> не анимировано -><br/>режим (альфа/CMYK) -> LANCZOS <= MEDIA_AVIF_MAX_EDGE<br/>-> AVIF(quality, speed)"]
        SIZE["AVIF меньше оригинала? нет -> выход,<br/>оригинал остаётся"]
        CAS["put_object(stem.avif, image/avif)<br/>-> CAS-обмен в БД: update ... where поле = прежний ключ"]
        DEL["после обмена: delete_media_object<br/>через MEDIA_ORIGINAL_GRACE_SECONDS;<br/>0 строк - свежий .avif удаляется (гонка)"]

        HEAD --> GET --> PILLOW --> SIZE --> CAS --> DEL
        GUARD --> HEAD
    end

    WORKER --> GUARD
```

Реестр «метка -> модель/поле» - `media/services/registry.py`
(`user.avatar_key`, `recipe.image_key`, `recipe_block.object_key`
(только kind=image), `recipe_gallery_item.object_key`); целевой ключ -
тот же путь/стем с суффиксом `.avif` (`media/domain/avif.py`). Задача
ретраится с бэкоффом (max 5); оригинал никогда не удаляется без
успешного CAS-обмена. Существующие картинки догоняются командой
`manage.py enqueue_media_conversions` (вызывается деплой-скриптом после
сидов, идемпотентна). Параметры: env `MEDIA_AVIF_MAX_EDGE` (2400),
`MEDIA_AVIF_QUALITY` (60), `MEDIA_AVIF_SPEED` (6),
`MEDIA_ORIGINAL_GRACE_SECONDS` (600).
