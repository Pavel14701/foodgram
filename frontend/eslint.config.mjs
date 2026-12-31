import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import eslintConfigPrettier from "eslint-config-prettier";
import globals from "globals";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import tseslint from "typescript-eslint";

export default defineConfig([
  {
    ignores: [
      "dist/**",
      "build/**",
      "node_modules/**",
      "src/api/generated/**",
    ],
  },
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  ...tseslint.configs.stylisticTypeChecked,
  {
    files: ["**/*.{ts,tsx}"],
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    plugins: {
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": [
        "error",
        { allowConstantExport: true },
      ],
      "no-shadow": "off",
      "@typescript-eslint/no-shadow": "error",
      "@typescript-eslint/consistent-type-imports": [
        "error",
        { prefer: "type-imports", fixStyle: "inline-type-imports" },
      ],
      "@typescript-eslint/explicit-function-return-type": [
        "error",
        { allowExpressions: true, allowTypedFunctionExpressions: true },
      ],
      "id-length": ["error", { min: 2, properties: "never" }],
      "id-denylist": [
        "error",
        "data",
        "info",
        "item",
        "res",
        "result",
        "val",
        "value",
      ],
    },
  },
  {
    // *.scss.d.ts генерируются `npm run gen:scss` (typed-scss-modules).
    files: ["**/*.d.ts"],
    rules: {
      "id-denylist": "off",
      "@typescript-eslint/consistent-type-definitions": "off",
    },
  },
  {
    // src/di зафиксирован планом миграции: правки стиля в нём не применяем.
    files: ["src/di/**"],
    rules: {
      "id-denylist": "off",
      "react-refresh/only-export-components": "off",
    },
  },
  {
    // Icons: один файл: компоненты + экспорт объекта иконок.
    files: ["src/components/icons/index.tsx"],
    rules: {
      "react-refresh/only-export-components": "off",
    },
  },
  {
    // `value`: публичный контракт: контролируемые инпуты React и форма тегов
    // из легаси (useTags). Переименование сломало бы API компонентов.
    // recipe-form: форма тегов и блоки вынесены в отдельные файлы,
    // контракт `value` (флажок тега, сброс input) переехал вместе с ними.
    files: [
      "src/components/checkbox/index.tsx",
      "src/components/checkbox-group/index.tsx",
      "src/components/input/index.tsx",
      "src/components/textarea/index.tsx",
      "src/components/recipes-list.tsx",
      "src/components/recipe-form/index.tsx",
      "src/components/recipe-form/shared.ts",
      "src/components/recipe-form/use-tags.ts",
      "src/components/recipe-form/use-blocks.ts",
      "src/components/checkbox-group/index.test.tsx",
    ],
    rules: {
      "id-denylist": "off",
    },
  },
  {
    // Node-скрипты: глобальное окружение Node.js.
    files: ["scripts/**/*.mjs"],
    languageOptions: {
      globals: { ...globals.node },
    },
  },
  {
    // В тестах мок-фабрики vi.fn() по определению нетипизированы.
    // api-mock.ts: общий мок src/api для тестов RecipeForm (фабрика
    // vi.mock в тестовых файлах возвращает его без изменений).
    files: [
      "**/*.test.{ts,tsx,mts}",
      "src/components/recipe-form/__tests__/api-mock.ts",
    ],
    rules: {
      "@typescript-eslint/no-unsafe-return": "off",
    },
  },
  {
    files: ["**/*.{js,mjs,cjs}"],
    ...tseslint.configs.disableTypeChecked,
  },
  eslintConfigPrettier,
]);
