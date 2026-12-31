# Frontend

Руководство по клиентской части: стек, слои, генерируемые типы, работа с
данными и тесты. Общая архитектура и диаграммы: [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. Стек

React 19, TypeScript 6 (строгий tsconfig), Vite 8, TanStack Query 5,
React Router 8, Sass; текст шагов рецепта редактируется в TipTap.
Тесты: Vitest 5 + Testing Library. ESLint `strictTypeChecked` с
`--max-warnings 0`, Prettier.

## 2. Структура `src/`

```text
src/
|-- api/
|   |-- client.ts            # fetch-обёртка: базовый URL, authToken (localStorage), ошибки
|   |-- adapters/            # по домену: auth, users, recipes, tags, ingredients,
|   |                        # subscriptions, uploads, mailings; пути /api/v1/**;
|   |                        # тесты рядом (*.test.ts)
|   `-- generated/types.ts   # типы из openapi-typescript - не изменять вручную
|-- di/                      # слой данных
|   |-- ports.ts             # типизированный контекст зависимостей
|   |-- provider.tsx         # React-провайдер портов
|   |-- QueryProvider.tsx    # фабрика и singleton QueryClient
|   `-- query-cache.ts       # queryKeys, STALE-времена, обновление кэша после мутаций
|-- configs/                 # tags.ts (дефолтные теги и их порядок), errors.ts,
|                            # colors.ts, navigation.tsx
|-- pages/<page>/            # маршруты; бочка src/pages/index.ts;
|                            #   стили страницы рецепта - партиалы
|                            #   pages/recipe/_*.scss (@use в recipe.module.scss)
|-- components/<name>/       # index.tsx + *.module.scss (+ сгенерированный *.scss.d.ts)
|-- styles/                  # tokens, mixins, global
|-- fonts/ images/
|-- utils/                   # ingredients, recipe-blocks, page-param, video-links
`-- test/                    # setup.ts (jest-dom), query-test.tsx (обёртка QueryClient),
                             # scss-rules.ts (статические тесты стилей)
```

Страницы (`src/pages/`): каталог рецептов (`main`), карточка рецепта
(`single-card`), создание и правка рецепта (`recipe-create`,
`recipe-edit`), профиль пользователя (`user`), подписки
(`subscriptions`), избранное (`favorites`), корзина (`cart`), вход и
регистрация (`signin`, `signup`), смена пароля и аватара
(`change-password`, `update-avatar`, `forgot-password`,
`reset-password-confirm`), почтовые страницы (`email-confirm`,
`unsubscribe`), статические (`about`, `technologies`, `not-found`).

Маршруты писем: `/email-confirm` (подтверждение email),
`/reset-password/confirm` (установка нового пароля по ссылке),
`/forgot-password` (запрос письма сброса), `/unsubscribe` (отписка от
рассылок в один клик).

## 3. Генерируемые артефакты

| Артефакт | Команда | Источник | Изменять вручную |
|---|---|---|---|
| `src/api/generated/types.ts` | `npm run gen:api` (openapi-typescript + prettier) | `postman/specs/openapi.yaml` | нет |
| `**/*.scss.d.ts` | `npm run gen:scss` | `*.module.scss` | нет |

Правка API всегда начинается со спеки; после неё выполняются `gen:api`,
`gen:scss` и `npm run check`. `npm run gen:api` самостоятельно приводит
`types.ts` к стилю Prettier.

## 4. Слой данных (`di/`)

- Компоненты и страницы не обращаются к `fetch` напрямую, только к
  адаптерам через порты из `di/ports.ts`.
- Серверное состояние - TanStack Query: ключи запросов и времена
  устаревания собраны в `query-cache.ts`; мутации обновляют кэш
  централизованно (без ручных инвалидаций по компонентам).
- `QueryProvider.tsx` создаёт единый `QueryClient`; в тестах используется
  обёртка `test/query-test.tsx`.

## 5. Стиль кода

- tsconfig: `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`,
  `noImplicitOverride`, `verbatimModuleSyntax`; в рукописном коде запрещены
  `any` и `@ts-ignore`.
- ESLint: `strictTypeChecked` + `stylisticTypeChecked`, `--max-warnings 0`;
  исключения - только узкие и с комментарием (генерируемые файлы, иконки).
- Именование: компоненты в папках с `index.tsx`, стили: `*.module.scss`,
  типы стилей - через `gen:scss`.
- Дефолтные теги (завтрак, обед, ужин, десерт, напиток) и их порядок
  заданы в `src/configs/tags.ts` и повторяют сид бэкенда
  (`foodgram/seeding/constants.py::DEFAULT_TAGS`); состав и порядок
  проверяет регрессионный тест `src/configs/tags.test.ts`. Ряд фильтров
  каталога строится по этому порядку; на карточке рецепта теги
  показываются дефолтными первыми, до трёх штук плюс счётчик «+N».
- Конвенции вёрстки и цвета проверяет статический тест
  `src/test/styles-regressions.test.ts`: акцентный синий
  (`t.$color-accent`) разрешён только селекторам из allowlist
  (`findAccentViolations` в `src/test/scss-rules.ts`), плюс правила
  раскладки карточки и страницы рецепта, которые в jsdom не проверить.
  Стили страницы рецепта собраны из частей: `pages/recipe.module.scss`
  подключает партиалы `pages/recipe/_*.scss` через `@use`, тест читает
  их конкатенацию; исходники редактора рецепта
  (`components/recipe-form`) он проверяет так же - конкатенацией
  `index.tsx` и его секций.

## 6. Тесты

418 тестов в 47 файлах: адаптеры всех доменов (`auth`, `recipes`,
`mailings` и другие), конфигурация ошибок и тегов, `di/query-cache`,
утилиты (`ingredients`, `recipe-blocks`, `video-links`, `page-param`),
компоненты (recipe-form с предпросмотром, recipe-blocks с вариантами
галерей, recipe-text-editor, recipes-list, tags-container,
email-settings, pagination, checkbox-group, protected-route, button,
input), страницы (signin, signup, single-card, cart, subscriptions,
user, email-confirm, forgot-password, reset-password-confirm,
unsubscribe, not-found) и статические тесты стилей. Тесты
`recipe-form` лежат в `components/recipe-form/__tests__/`
(создание: блоки, ингредиенты, теги, отправка и предпросмотр; режим
правки) и собирают компонент из тех же частей, что и страница.
Обёртка QueryClient: `src/test/query-test.tsx`; изоляция сети -
моки адаптеров.

Запуск: `npm run test:run` либо полный контур `npm run check`.

## 7. Ежедневный цикл

```bash
cd frontend
npm ci                     # первый раз или после смены зависимостей
npm run dev                # Vite на http://localhost:5173
npm run check              # typecheck + lint + format + тесты
npm run gen:api            # после правок спеки (вместе с кодогенерацией бэкенда)
npm run gen:scss           # после создания/переименования *.module.scss
```

Прокси на бэкенд в dev-режиме и полный e2e-контур: [TESTING.md](TESTING.md).
