# Frontend

Руководство по клиентской части: стек, слои, генерируемые типы, работа с
данными и тесты. Общая архитектура и диаграммы — в [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. Стек

React 19, TypeScript 6 (строгий tsconfig), Vite 8, TanStack Query 5,
React Router 8, Sass; тесты — Vitest 5 + Testing Library. ESLint
`strictTypeChecked` с `--max-warnings 0`, Prettier.

## 2. Структура `src/`

```text
src/
├── api/
│   ├── client.ts            # fetch-обёртка: базовый URL, authToken (localStorage), ошибки
│   ├── adapters/            # по домену: auth, users, recipes, tags, ingredients,
│   │                        # subscriptions, uploads; пути /api/v1/**; тесты рядом (*.test.ts)
│   └── generated/types.ts   # типы из openapi-typescript — не изменять вручную
├── di/                      # слой данных
│   ├── ports.ts             # типизированный контекст зависимостей
│   ├── provider.tsx         # React-провайдер портов
│   ├── QueryProvider.tsx    # фабрика и singleton QueryClient
│   └── query-cache.ts       # queryKeys, STALE-времена, обновление кэша после мутаций
├── pages/<page>/            # маршруты; бочка src/pages/index.ts
├── components/<name>/       # index.tsx + *.module.scss (+ сгенерированный *.scss.d.ts)
├── styles/                  # tokens, mixins, global
├── fonts/ images/
└── test/                    # setup.ts (jest-dom), query-test.tsx (обёртка QueryClient)
```

## 3. Генерируемые артефакты

| Артефакт | Команда | Источник | Изменять вручную |
|---|---|---|---|
| `src/api/generated/types.ts` | `npm run gen:api` (openapi-typescript + prettier) | `postman/specs/openapi.yaml` | нет |
| `**/*.scss.d.ts` | `npm run gen:scss` | `*.module.scss` | нет |

Правка API всегда начинается со спеки; после неё выполняются `gen:api`,
`gen:scss` и `npm run check`. `npm run gen:api` самостоятельно приводит
`types.ts` к стилю Prettier.

## 4. Слой данных (`di/`)

- Компоненты и страницы не обращаются к `fetch` напрямую — только к
  адаптерам через порты из `di/ports.ts`.
- Серверное состояние — TanStack Query: ключи запросов и времена
  устаревания собраны в `query-cache.ts`; мутации обновляют кэш
  централизованно (без ручных инвалидаций по компонентам).
- `QueryProvider.tsx` создаёт единый `QueryClient`; в тестах используется
  обёртка `test/query-test.tsx`.

## 5. Стиль кода

- tsconfig: `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`,
  `noImplicitOverride`, `verbatimModuleSyntax`; в рукописном коде запрещены
  `any` и `@ts-ignore`.
- ESLint: `strictTypeChecked` + `stylisticTypeChecked`, `--max-warnings 0`;
  исключения — только узкие и с комментарием (генерируемые файлы, иконки).
- Именование: компоненты в папках с `index.tsx`, стили — `*.module.scss`,
  типы стилей — через `gen:scss`.

## 6. Тесты

73 теста в 18 файлах: адаптеры всех доменов (`auth`, `recipes`), конфигурация ошибок,
компоненты (recipe-form, recipes-list, button, input, pagination,
checkbox-group, protected-route), страницы (signin, not-found). Обёртка
QueryClient — `src/test/query-test.tsx`; изоляция сети — моки адаптеров.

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

Прокси на бэкенд в dev-режиме и полный e2e-контур — [TESTING.md](TESTING.md).
