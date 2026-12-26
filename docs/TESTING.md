# Тестирование

Стратегия, все контуры проверок и их запуск. Архитектура — в
[ARCHITECTURE.md](ARCHITECTURE.md), устройство бэкенда — в [BACKEND.md](BACKEND.md).

## 1. Контуры проверок

| Контур | Что проверяет | Когда выполняется | Время |
|---|---|---|---|
| Снапшот-тесты генератора | вывод кодогенератора байт-в-байт (реальная спека + 8 синтетических спецификаций) | каждый PR | ~3 с |
| Property-тесты (hypothesis) | pymap, wiring, топологический порядок схем: детерминизм, корректные ошибки | каждый PR | ~2 с |
| Тест изоляции слоёв | `api/generated` не импортирует модели/логику; контроллеры резолвят только порты | каждый PR | <1 с |
| Backend unit/поведенческие | 143 теста через Django Client на реальных маршрутах | каждый PR | ~3 с |
| Frontend | 73 теста (vitest): адаптеры всех доменов, компоненты, страницы | каждый PR | ~30 с |
| Schemathesis | fuzzing живого API против контракта (5xx и несоответствия — провал) | PR и push | ~2 мин |
| E2E смоук | 9-шаговый сценарий: регистрация → вход → presign → PUT → рецепт → избранное → PDF → фильтр | локально / по необходимости | ~10 с |
| Мутационные тесты (mutmut) | качество тестов логики (`src/*/logic.py`) и генератора | nightly | часы |

## 2. Снапшот-тесты генератора

`backend/tools/codegen/tests/test_codegen_golden.py` фиксирует вывод
генератора байт-в-байт:

- `goldens/real_spec/` — полный вывод для рабочей спеки (10 файлов);
- `goldens/synthetic/<случай>/` — 8 минимальных спецификаций на отдельные
  возможности (nullable-union, enum, вложенные массивы с ограничениями,
  пагинация DMR, raw-ответ, binary, webhooks пустые/с событиями).

Правила изменения: снапшот-фикстуры обновляются отдельно от правок
генератора, одним изменением с пояснением причины. Механизм:
`UPDATE_GOLDENS=1 uv run --locked pytest tests/test_codegen_golden.py`.
Без переменной любое расхождение — падение теста с указанием файла и первой
разошедшейся строки.

## 3. Backend: запуск и устройство

```bash
cd backend
uv run pytest -q                     # 143 теста
uv run ruff check . && uv run mypy   # стиль и строгая типизация
uv run pyright                       # второй тип-чекер (строгий)
uv run bandit -r src/foodgram src/api src/recipes src/cart scripts -ll
```

- Локально используется SQLite (`DJANGO_DB_ENGINE=sqlite`); CI поднимает
  реальные PostgreSQL и Redis (services в `backend.yml`).
- Общие фикстуры — `tests/conftest.py`: autouse-кэш locmem, быстрый хэшер
  паролей (MD5 вместо Argon2), подмена контейнера dishka на
  `InMemoryStorage`/`InMemoryRedis` (`tests/di.py`).
- Фабрики — `tests/factories.py`: типизированные функции вместо factory-boy.
- Поведенческие тесты ходят через Django Client по реальным маршрутам
  (`/api/v1/...`) и проверяют коды ответов и семантику полезной нагрузки
  (AND-фильтры тегов, 403 чужого рецепта, частичное обновление PATCH и т.д.).

## 4. Frontend: запуск

```bash
cd frontend
npm run test:run     # 59 тестов
npm run check        # typecheck + lint + format + тесты
```

Обёртка TanStack Query — `src/test/query-test.tsx`; сетевые адаптеры
подменяются моками; DOM-тесты — Testing Library.

## 5. Schemathesis (контрактный fuzzing живого API)

Скрипт — `backend/scripts/schema_check.py`; спецификация берётся живьём с
`/api/docs/openapi.json/` (тот же рендер, что потребляет кодогенератор).

```bash
# поднять дев-стек и дождаться web, затем:
SCHEMA_CHECK_MAX_TIME=90 uv run python -m scripts.schema_check
```

Ожидаемый шум подавляется и подсчитывается: 401 без токена (скрипт ходит
анонимно) и Django-фолбэк 404 HTML для нецелочисленных path-параметров.
5xx и несоответствие контракту — провал. Найденные ранее проблемы
(int64-переполнение, NUL-байты в тексте) закрыты и покрыты регрессионными
тестами.

## 6. E2E смоук на живом стеке

```bash
cd backend
cp .env.example .env                 # один раз
docker compose up -d --build         # PostgreSQL, Redis, Garage, web
                                     # ключи S3 выдаются автоматически
uv run python tests/e2e_smoke.py     # 9 шагов: register → login → presign →
                                     # PUT → createRecipe → getRecipe → favorite →
                                     # download PDF → list по тегу
uv run python -m scripts.schema_check
docker compose down
```

Скрипт использует `/api/v1/**` и Garage напрямую (`localhost:3900`) для
проверки presign-PUT, поэтому выполняется против дев-стека, а не через
прод-прокси.

## 7. Мутационные тесты (nightly)

`mutmut` проверяет, что тесты ловят изменения кода: мутируются
`src/{foodgram,recipes,cart}/logic.py` и `wiring.py`, `pymap.py`,
`operations.py` генератора. Запускается ночью (`mutation-nightly.yml`),
результат не блокирует PR. Полный прогон занимает часы; конфигурация —
`backend/setup.cfg` (`[mutmut]`).

## 8. Правила изменения проверок

- Снапшот-фикстуры генератора — отдельным изменением с пояснением
  (см. §2); правки эмиттеров и обновление фикстур не смешиваются.
- Новый функционал сопровождается тестами в том же PR; поведение API —
  поведенческим тестом через Django Client.
- Найденные автоматикой баги (schemathesis, fuzzing) закрываются
  централизованной обработкой + регрессионным тестом — как `OverflowError`
  и `DataError` в `api/errors.py`.
