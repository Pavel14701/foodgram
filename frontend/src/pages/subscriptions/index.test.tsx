import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect } from "react";
import type { ReactElement } from "react";
import {
  Link,
  MemoryRouter,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router";
import type { Location } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithQuery } from "../../test/query-test";

const listSubscriptionsMock = vi.fn();

// Тяжёлый RecipeForm тянет tiptap-зависимости через barrel "../components" -
// в тесте подписок он не нужен, изолируем его (тест проверяет Pagination).
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError: стаб нужен в моке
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

/** Записывает текущий location роутера: для проверок URL-состояния. */
let currentLocation: Location | undefined;

function LocationProbe(): null {
  const location = useLocation();
  // эффект: присваивать внешнюю переменную в теле компонента запрещено
  // (правило react-compiler), а effect-flush к моменту проверок уже случился
  useEffect(() => {
    currentLocation = location;
  }, [location]);
  return null;
}

function BackButton(): ReactElement {
  const navigate = useNavigate();
  return (
    <button
      onClick={() => {
        void navigate(-1);
      }}
    >
      Назад
    </button>
  );
}

function renderSubscriptions(initialEntry = "/subscriptions"): void {
  renderWithQuery(
    <MemoryRouter initialEntries={[initialEntry]}>
      <LocationProbe />
      <Subscriptions />
    </MemoryRouter>,
  );
}

function mockSubscriptions(): void {
  listSubscriptionsMock.mockReset().mockResolvedValue({
    count: 600,
    num_pages: 100,
    per_page: 6,
    page: { number: 1, object_list: [] },
  });
}

describe("Subscriptions", () => {
  beforeEach(() => {
    mockSubscriptions();
    currentLocation = undefined;
  });

  it("запрашивает подписки с limit=6", async () => {
    renderSubscriptions();
    await screen.findByText("Мои подписки");
    // лимит запроса совпадает с лимитом, переданным в Pagination
    expect(listSubscriptionsMock).toHaveBeenCalledWith({
      page: 1,
      limit: 6,
      recipes_limit: 3,
    });
  });

  it("count=600: в DOM не больше 5 номеров страниц и есть многоточие", async () => {
    // претензия клиента: при сотнях страниц не должно быть сотен кнопок;
    // count=600 при limit=6 -> 100 страниц, окно: 1 2 3 4 ... 100
    renderSubscriptions();
    // ждём данные запроса: пагинация появляется только после ответа
    const numbers = await screen.findAllByText(/^[0-9]+$/);
    expect(numbers.length).toBeLessThanOrEqual(5);
    expect(numbers.map((element) => element.textContent)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "100",
    ]);
    expect(screen.getByText("...")).toBeInTheDocument();
    expect(screen.queryByText("50")).not.toBeInTheDocument();
  });

  it("при монтировании scrollTo не вызывается", async () => {
    const scrollToSpy = vi
      .spyOn(window, "scrollTo")
      .mockReturnValue(undefined);
    renderSubscriptions("/subscriptions?page=3");
    await screen.findByText("Мои подписки");
    expect(scrollToSpy).not.toHaveBeenCalled();
    scrollToSpy.mockRestore();
  });
});

describe("Subscriptions: страница в URL", () => {
  beforeEach(() => {
    mockSubscriptions();
    currentLocation = undefined;
  });

  it("глубокая ссылка ?page=3 запрашивает страницу 3, пагинация активна на 3", async () => {
    renderSubscriptions("/subscriptions?page=3");
    // ждём данные запроса: пагинация появляется только после ответа
    await screen.findByText("100");
    expect(listSubscriptionsMock).toHaveBeenCalledWith({
      page: 3,
      limit: 6,
      recipes_limit: 3,
    });
    expect(screen.getByText("3")).toHaveClass("paginationItemActive");
  });

  it("клик по «2» пишет ?page=2 в URL и скроллит наверх", async () => {
    const scrollToSpy = vi
      .spyOn(window, "scrollTo")
      .mockReturnValue(undefined);
    renderSubscriptions();
    // ждём данные запроса: пагинация появляется только после ответа
    await screen.findByText("100");
    await userEvent.click(screen.getByText("2"));
    expect(currentLocation?.search).toBe("?page=2");
    expect(scrollToSpy).toHaveBeenCalledTimes(1);
    expect(scrollToSpy).toHaveBeenCalledWith(0, 0);
    expect(listSubscriptionsMock).toHaveBeenLastCalledWith({
      page: 2,
      limit: 6,
      recipes_limit: 3,
    });
    scrollToSpy.mockRestore();
  });

  it("после возврата назад страница восстанавливается из URL", async () => {
    renderWithQuery(
      <MemoryRouter initialEntries={["/subscriptions?page=2"]}>
        <LocationProbe />
        <Routes>
          <Route
            path="/subscriptions"
            element={
              <>
                <Subscriptions />
                <Link to="/other">Другая страница</Link>
              </>
            }
          />
          <Route path="/other" element={<BackButton />} />
        </Routes>
      </MemoryRouter>,
    );
    await screen.findByText("Мои подписки");
    expect(listSubscriptionsMock).toHaveBeenCalledWith({
      page: 2,
      limit: 6,
      recipes_limit: 3,
    });
    await userEvent.click(screen.getByText("Другая страница"));
    expect(currentLocation?.pathname).toBe("/other");
    await userEvent.click(screen.getByText("Назад"));
    expect(currentLocation?.search).toBe("?page=2");
    // данные страницы 2 в кэше TanStack (staleTime 60с): рендер мгновенный
    expect(await screen.findByText("Мои подписки")).toBeInTheDocument();
    await screen.findByText("100");
    expect(screen.getByText("2")).toHaveClass("paginationItemActive");
    expect(listSubscriptionsMock).toHaveBeenLastCalledWith({
      page: 2,
      limit: 6,
      recipes_limit: 3,
    });
  });
});
