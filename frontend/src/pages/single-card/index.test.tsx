import { screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../../api/generated/types";
import { renderWithQuery } from "../../test/query-test";

const getRecipeMock = vi.fn();

// Страница импортирует barrel components, который тянет тяжёлый
// RecipeForm — тесту страницы он не нужен, стабим точку экспорта.
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError — стаб нужен в моке
  ApiError: class ApiError extends Error {},
  NotFoundError: class NotFoundError extends Error {},
  api: {
    recipes: {
      getRecipe: (...args: unknown[]) => getRecipeMock(...args),
      getRecipeLink: vi.fn().mockResolvedValue({ link: "https://x.y/r" }),
    },
  },
}));

const { SingleCard } = await import("./index");

type RecipeOut = components["schemas"]["RecipeOut"];

const recipe: RecipeOut = {
  id: 42,
  name: "Котлеты по-домашнему",
  image: "https://example.com/kotlety.jpg",
  text: "Жарить 20 минут",
  cooking_time: 45,
  tags: [{ id: 3, name: "Обед", slug: "обед" }],
  author: {
    id: 7,
    username: "povar",
    first_name: "Иван",
    last_name: "Поваров",
    is_subscribed: false,
    avatar: null,
  },
  ingredients: [
    {
      id: 11,
      name: "Фарш",
      measurement_unit: "г",
      amount: 500,
      alternatives: [],
    },
  ],
  blocks: [
    { id: 1, kind: "text", order: 0, text: "## Шаг 1\n\nСлепить котлеты" },
    {
      id: 2,
      kind: "gallery",
      order: 1,
      items: [{ id: 21, url: "https://s.example/g1.avif", order: 0 }],
    },
  ],
  is_favorited: false,
  is_in_shopping_cart: false,
};

/** Роут с реальным :id — страница читает его через useParams. */
function renderCard(): void {
  renderWithQuery(
    <MemoryRouter initialEntries={["/recipes/42"]}>
      <Routes>
        <Route
          path="/recipes/:id"
          element={<SingleCard updateOrders={() => undefined} />}
        />
        <Route path="*" element={<p>не найдено</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

/** Хук на хешированный класс CSS-модуля: селектор по подстроке имени. */
function queryByClassSuffix(suffix: string): Element | null {
  return document.querySelector(`[class*="${suffix}"]`);
}

describe("SingleCard: раскладка шапки и контент-блоков", () => {
  beforeEach(() => {
    getRecipeMock.mockReset().mockResolvedValue(recipe);
  });

  it("шапка двухколоночная (обложка + мета), H1 и теги на месте", async () => {
    renderCard();
    expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent(
      "Котлеты по-домашнему",
    );
    const header = queryByClassSuffix("single-card__header");
    expect(header).not.toBeNull();
    // Обложка и мета-колонка лежат внутри шапки
    expect(
      header?.querySelector('[class*="single-card__image"]'),
    ).not.toBeNull();
    const metaColumn = header?.querySelector('[class*="single-card__info"]');
    expect(metaColumn).not.toBeNull();
    // H1 внутри мета-колонки шапки
    expect(metaColumn?.querySelector("h1")).not.toBeNull();
    // Теги получили класс выравнивания по левому краю страницы
    const tags = metaColumn?.querySelector('[class*="single-card__tags"]');
    expect(tags).not.toBeNull();
    expect(tags?.textContent).toContain("Обед");
  });

  it("контент-блоки — отдельная полноширинная секция ПОД шапкой, не внутри мета-колонки", async () => {
    renderCard();
    await screen.findByRole("heading", { level: 1 });
    // Контент блока отрендерился
    expect(
      screen.getByRole("heading", { level: 2, name: "Шаг 1" }),
    ).toBeInTheDocument();
    const blocksSection = queryByClassSuffix("single-card__blocks");
    expect(blocksSection).not.toBeNull();
    const header = queryByClassSuffix("single-card__header");
    const metaColumn = header?.querySelector('[class*="single-card__info"]');
    // Секция блоков — не внутри мета-колонки правой колонки шапки
    expect(metaColumn?.contains(blocksSection ?? null)).toBe(false);
    // И не внутри самой шапки: полноценный сосед ниже
    expect(header?.contains(blocksSection ?? null)).toBe(false);
    const root = queryByClassSuffix("single-card");
    expect(root?.contains(blocksSection ?? null)).toBe(true);
  });

  it("галерея из блока рендерится в той же секции под шапкой", async () => {
    renderCard();
    await screen.findByRole("heading", { level: 1 });
    const blocksSection = queryByClassSuffix("single-card__blocks");
    expect(
      blocksSection?.querySelectorAll('img[alt="Фото рецепта"]'),
    ).toHaveLength(1);
  });
});
