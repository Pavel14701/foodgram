import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../api/generated/types";
import { renderWithQuery } from "../test/query-test";

const listTagsMock = vi.fn();
const listRecipesMock = vi.fn();

vi.mock("../api", () => ({
  // configs/errors делает instanceof ApiError — стаб нужен в моке
  ApiError: class ApiError extends Error {},
  api: {
    tags: { listTags: () => listTagsMock() },
    recipes: {
      listRecipes: (...args: unknown[]) => listRecipesMock(...args),
      addFavorite: vi.fn().mockResolvedValue(undefined),
      removeFavorite: vi.fn().mockResolvedValue(undefined),
      addToShoppingCart: vi.fn().mockResolvedValue(undefined),
      removeFromShoppingCart: vi.fn().mockResolvedValue(undefined),
    },
  },
}));

const { RecipesList } = await import("./recipes-list");

type RecipeOut = components["schemas"]["RecipeOut"];

interface ListRecipesParams {
  tags?: string[];
  page?: number;
}

const recipe: RecipeOut = {
  id: 1,
  name: "Борщ",
  image: "https://example.com/borsch.jpg",
  text: "Варить час",
  cooking_time: 60,
  tags: [{ id: 1, name: "Обед", slug: "обед" }],
  author: {
    id: 1,
    username: "povar",
    first_name: "Иван",
    last_name: "Поваров",
    is_subscribed: false,
    avatar: null,
  },
  ingredients: [
    {
      id: 1,
      name: "Свёкла",
      measurement_unit: "г",
      amount: 200,
      alternatives: [],
    },
  ],
  attachments: [],
  is_favorited: false,
  is_in_shopping_cart: false,
};

function renderList(): void {
  renderWithQuery(
    <MemoryRouter>
      <RecipesList title="Рецепты" updateOrders={() => undefined} />
    </MemoryRouter>,
  );
}

/** Чекбоксы тегов живут в отдельном контейнере — тег на карточке тоже "Обед". */
function getCheckboxGroup(): HTMLElement {
  const group = document.querySelector(".checkboxGroupItems");
  if (!(group instanceof HTMLElement)) {
    throw new Error("не найден контейнер тегов");
  }
  return group;
}

function lastListRecipesCall(): ListRecipesParams | undefined {
  const calls = listRecipesMock.mock.calls as unknown as [ListRecipesParams][];
  return calls.at(-1)?.[0];
}

describe("RecipesList", () => {
  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue([
      { id: 1, name: "Обед", slug: "обед" },
      { id: 2, name: "Завтрак", slug: "завтрак" },
    ]);
    listRecipesMock
      .mockReset()
      .mockResolvedValue({ count: 1, page: { object_list: [recipe] } });
  });

  it("загружает теги и рецепты, рендерит карточки", async () => {
    renderList();
    expect(await screen.findByText("Борщ")).toBeInTheDocument();
    const group = getCheckboxGroup();
    expect(within(group).getByText("Обед")).toBeInTheDocument();
    expect(within(group).getByText("Завтрак")).toBeInTheDocument();
    expect(listTagsMock).toHaveBeenCalledTimes(1);
    expect(listRecipesMock).toHaveBeenCalled();
  });

  it("выключение тега перезапрашивает список с фильтром", async () => {
    renderList();
    await screen.findByText("Борщ");
    await userEvent.click(within(getCheckboxGroup()).getByText("Обед"));
    const lastCall = lastListRecipesCall();
    expect(lastCall).toBeDefined();
    if (lastCall === undefined) {
      throw new Error("listRecipes не вызван");
    }
    expect(lastCall.tags).toEqual(["завтрак"]);
    expect(lastCall.page).toBe(1);
  });

  it("ошибка загрузки показывается инлайн", async () => {
    listRecipesMock
      .mockReset()
      .mockRejectedValue(new Error("Сеть недоступна"));
    renderList();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Сеть недоступна",
    );
  });
});

describe("RecipesList: пустые теги", () => {
  it("рендерится без тегов без падений", async () => {
    listTagsMock.mockReset().mockResolvedValue([]);
    renderList();
    await screen.findByText("Рецепты");
    expect(screen.queryByText("Обед")).toBeNull();
    expect(listTagsMock).toHaveBeenCalledTimes(1);
  });
});
