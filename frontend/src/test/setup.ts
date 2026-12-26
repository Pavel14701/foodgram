import * as jestDomMatchers from "@testing-library/jest-dom/matchers";
import { cleanup } from "@testing-library/react";
import { afterEach, expect } from "vitest";

// Типы матчеров для TS (augmentation vitest.Assertion).
import "@testing-library/jest-dom/vitest";

// Явная регистрация: в этой версии jest-dom путь "/vitest" расширяет
// не тот экземпляр expect, поэтому матчеры добавляем вручную.
expect.extend(jestDomMatchers);

// Автоочистка RTL включается только при vitest globals — у нас явные импорты.
afterEach(() => {
  cleanup();
});
