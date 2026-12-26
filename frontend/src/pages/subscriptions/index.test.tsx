import { screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithQuery } from "../../test/query-test";

const listSubscriptionsMock = vi.fn();

// Тяжёлый RecipeForm тянет tiptap-зависимости через barrel "../components" —
// в тесте подписок он не нужен, изолируем его (тест проверяет Pagination).
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError — стаб нужен в моке
  ApiError: class ApiError extends Error {},
  api: {
    subscriptions: {
      listSubscriptions: (...args: unknown[]) =>
        listSubscriptionsMock(...args),
      subscribe: vi.fn().mockResolvedValue(undefined),
      unsubscribe: vi.fn().mockResolvedValue(undefined),
    },
  },
}));

const { Subscriptions } = await import("./index");

describe("Subscriptions", () => {
  beforeEach(() => {
    listSubscriptionsMock.mockReset().mockResolvedValue({
      count: 600,
      num_pages: 100,
      per_page: 6,
      page: { number: 1, object_list: [] },
    });
  });

  it("запрашивает подписки с limit=6", async () => {
    renderWithQuery(<Subscriptions />);
    await screen.findByText("Мои подписки");
    // лимит запроса совпадает с лимитом, переданным в Pagination
    expect(listSubscriptionsMock).toHaveBeenCalledWith({
      page: 1,
      limit: 6,
      recipes_limit: 3,
    });
  });

  it("count=600 — в DOM не больше 5 номеров страниц и есть многоточие", async () => {
    // претензия клиента: при сотнях страниц не должно быть сотен кнопок;
    // count=600 при limit=6 → 100 страниц, окно: 1 2 3 4 … 100
    renderWithQuery(<Subscriptions />);
    // ждём данные запроса — пагинация появляется только после ответа
    const numbers = await screen.findAllByText(/^[0-9]+$/);
    expect(numbers.length).toBeLessThanOrEqual(5);
    expect(numbers.map((element) => element.textContent)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "100",
    ]);
    expect(screen.getByText("…")).toBeInTheDocument();
    expect(screen.queryByText("50")).not.toBeInTheDocument();
  });
});
