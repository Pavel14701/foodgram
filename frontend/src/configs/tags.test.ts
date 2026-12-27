import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { DEFAULT_TAG_SLUGS, defaultTagRank, isDefaultTagSlug } from "./tags";

/**
 * Проверка дефолтных тегов: состав и порядок фиксируются по сиду бэкенда
 * (backend/src/foodgram/seeding/constants.py::DEFAULT_TAGS): рассинхрон
 * даст другой ряд фильтров на главной и другой порядок тегов карточки.
 */
describe("DEFAULT_TAG_SLUGS: дефолтные теги ТЗ", () => {
  it("состав и порядок: как в сиде бэкенда", () => {
    expect([...DEFAULT_TAG_SLUGS]).toEqual([
      "breakfast",
      "lunch",
      "dinner",
      "dessert",
      "drink",
    ]);
  });

  it("комментарий ссылается на источник (сид бэкенда)", () => {
    const source = readFileSync(
      resolve(process.cwd(), "src/configs/tags.ts"),
      "utf8",
    );
    expect(source).toContain("seeding/constants.py");
    expect(source).toContain("DEFAULT_TAGS");
  });

  it("defaultTagRank: дефолтные по порядку, не-дефолтные и без slug: после всех", () => {
    expect(defaultTagRank("breakfast")).toBe(0);
    expect(defaultTagRank("drink")).toBe(4);
    expect(defaultTagRank("vyfvf")).toBe(5);
    expect(defaultTagRank(undefined)).toBe(5);
    expect(DEFAULT_TAG_SLUGS.length).toBe(5);
  });

  it("isDefaultTagSlug", () => {
    expect(isDefaultTagSlug("lunch")).toBe(true);
    expect(isDefaultTagSlug("обед")).toBe(false);
    expect(isDefaultTagSlug("")).toBe(false);
  });
});
