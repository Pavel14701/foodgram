import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../../api/generated/types";
import { queryKeys } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import { renderWithQuery } from "../../test/query-test";

const listRecipesAllMock = vi.fn();
const removeFromShoppingCartMock = vi.fn();
const downloadShoppingCartMock = vi.fn();

// Страница импортирует barrel components, который тянет тяжёлый
// RecipeForm: тесту страницы он не нужен, стабим точку экспорта.
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError: стаб нужен в моке
  ApiError: class ApiError extends Error {},
  api: {
    recipes: {
      listRecipesAll: (...args: unknown[]) => listRecipesAllMock(...args),
      removeFromShoppingCart: (...args: unknown[]) =>
        removeFromShoppingCartMock(...args),
      downloadShoppingCart: (...args: unknown[]) =>
        downloadShoppingCartMock(...args),
    },
  },
}));

const { Cart } = await import("./index");

type RecipeListOut = components["schemas"]["RecipeListOut"];

const cartRecipe: RecipeListOut = {
  id: 5,
  name: "Оливье",
  image: "https://example.com/olivier.jpg",
  text: "Нарезать и смешать",
  cooking_time: 40,
  tags: [],
  author: {
    id: 7,
    username: "povar",
    first_name: "Иван",
    last_name: "Поваров",
    is_subscribed: false,
    avatar: null,
  },
  ingredients: [],
  is_favorited: false,
  is_in_shopping_cart: true,
};

function renderCart(): void {
  renderWithQuery(
    <MemoryRouter>
      <Cart updateOrders={() => undefined} orders={1} />
    </MemoryRouter>,
  );
}

/** Кнопка удаления: ссылка с иконкой, только по хешированному классу. */
function getDeleteButton(): HTMLElement {
  const button = document.querySelector('[class*="purchaseDelete"]');
  if (!(button instanceof HTMLElement)) {
    throw new Error("не найдена кнопка удаления из корзины");
  }
  return button;
}

describe("Cart", () => {
  beforeEach(() => {
    listRecipesAllMock.mockReset().mockResolvedValue({
      count: 1,
      page: { object_list: [cartRecipe] },
    });
    removeFromShoppingCartMock.mockReset().mockResolvedValue(undefined);
    downloadShoppingCartMock.mockReset().mockResolvedValue({
      blob: new Blob(["список покупок"]),
      filename: "shopping-list.txt",
    });
    // Мутация патчит и инвалидирует singleton из di/QueryProvider, а рендер
    // идёт на свежем клиенте renderWithQuery: состояние кэша проверяем
    // на singleton (см. регрессию "/cart пуст, пока не перезагрузишь").
    queryClient.clear();
  });

  it("рендерит рецепты корзины и запрашивает их с фильтром покупок", async () => {
    renderCart();
    expect(await screen.findByText("Оливье")).toBeInTheDocument();
    expect(listRecipesAllMock).toHaveBeenCalledWith({
      is_in_shopping_cart: 1,
    });
  });

  it("удаление инвалидирует корзину и отфильтрованные списки рецептов, обычный список: нет (регрессия «/cart пуст, пока не перезагрузишь»)", async () => {
    const favoriteListKey = queryKeys.recipes({ page: 1, is_favorited: 1 });
    const plainListKey = queryKeys.recipes({ page: 1 });
    queryClient.setQueryData(queryKeys.cart(), {
      count: 1,
      page: { object_list: [cartRecipe] },
    });
    queryClient.setQueryData(favoriteListKey, {
      count: 0,
      page: { object_list: [] },
    });
    queryClient.setQueryData(plainListKey, {
      count: 1,
      page: { object_list: [cartRecipe] },
    });

    renderCart();
    await screen.findByText("Оливье");
    await userEvent.click(getDeleteButton());
    // подтверждение удаления: кнопка "Да" в попапе
    await userEvent.click(screen.getByRole("button", { name: "Да" }));

    expect(removeFromShoppingCartMock).toHaveBeenCalledWith(5);
    await waitFor(() => {
      expect(queryClient.getQueryState(queryKeys.cart())?.isInvalidated).toBe(
        true,
      );
    });
    expect(queryClient.getQueryState(favoriteListKey)?.isInvalidated).toBe(
      true,
    );
    expect(queryClient.getQueryState(plainListKey)?.isInvalidated).toBe(false);
  });
});
