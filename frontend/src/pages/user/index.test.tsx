import { screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ReactElement } from "react";
import { AuthContext, UserContext } from "../../contexts";
import type { components } from "../../api/generated/types";
import { renderWithQuery } from "../../test/query-test";

const getUserMock = vi.fn();
const listTagsMock = vi.fn();
const listRecipesMock = vi.fn();

// Страница импортирует barrel components, который тянет тяжёлый
// RecipeForm: тесту страницы он не нужен, стабим точку экспорта.
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError: стаб нужен в моке
  ApiError: class ApiError extends Error {},
  NotFoundError: class NotFoundError extends Error {},
  api: {
    users: {
      getUser: (...args: unknown[]) => getUserMock(...args),
      updateMe: vi.fn().mockResolvedValue(undefined),
    },
    auth: { resendEmailConfirm: vi.fn().mockResolvedValue(undefined) },
    tags: { listTags: () => listTagsMock() },
    recipes: {
      listRecipes: (...args: unknown[]) => listRecipesMock(...args),
      addFavorite: vi.fn().mockResolvedValue(undefined),
      removeFavorite: vi.fn().mockResolvedValue(undefined),
      addToShoppingCart: vi.fn().mockResolvedValue(undefined),
      removeFromShoppingCart: vi.fn().mockResolvedValue(undefined),
    },
    subscriptions: {
      subscribe: vi.fn().mockResolvedValue(undefined),
      unsubscribe: vi.fn().mockResolvedValue(undefined),
    },
  },
}));

const { User } = await import("./index");

type UserPublicOut = components["schemas"]["UserPublicOut"];
type RecipeOut = components["schemas"]["RecipeOut"];

const profileAuthor: UserPublicOut = {
  id: 7,
  username: "povar",
  first_name: "Иван",
  last_name: "Поваров",
  is_subscribed: false,
  avatar: null,
};

const recipe: RecipeOut = {
  id: 42,
  name: "Круассаны с миндалем",
  image: "https://example.com/croissant.jpg",
  text: "Печь 20 минут",
  cooking_time: 30,
  tags: [{ id: 4, name: "Десерт", slug: "десерт" }],
  author: profileAuthor,
  ingredients: [
    {
      id: 3,
      name: "яйца куриные",
      measurement_unit: "шт",
      amount: 1,
      alternatives: [],
    },
  ],
  blocks: [],
  is_favorited: false,
  is_in_shopping_cart: false,
};

interface ListRecipesParams {
  author?: number;
  tags?: string[];
  page?: number;
}

function lastListRecipesCall(): ListRecipesParams | undefined {
  const calls = listRecipesMock.mock.calls as unknown as [ListRecipesParams][];
  return calls.at(-1)?.[0];
}

function renderPage(
  viewerId: number | null,
  initialEntry = "/user/7",
): ReactElement {
  return (
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthContext.Provider value={viewerId !== null}>
        <UserContext.Provider
          value={
            viewerId === null
              ? {}
              : {
                  id: viewerId,
                  username: "viewer",
                  first_name: "Валера",
                  last_name: "Зритель",
                  email: "viewer@example.com",
                  is_subscribed: false,
                  avatar: null,
                }
          }
        >
          <Routes>
            <Route
              path="/user/:id"
              element={<User updateOrders={() => undefined} />}
            />
            <Route path="*" element={<p>не найдено</p>} />
          </Routes>
        </UserContext.Provider>
      </AuthContext.Provider>
    </MemoryRouter>
  );
}

describe("User: подписка на свой профиль", () => {
  beforeEach(() => {
    getUserMock.mockReset().mockResolvedValue(profileAuthor);
    // дефолтный слаг ТЗ: ряд фильтров показывает только дефолтные теги
    listTagsMock
      .mockReset()
      .mockResolvedValue([{ id: 4, name: "Десерт", slug: "dessert" }]);
    listRecipesMock
      .mockReset()
      .mockResolvedValue({ count: 1, page: { object_list: [recipe] } });
  });

  it("на своём профиле кнопки подписки нет", async () => {
    renderWithQuery(renderPage(7));
    await screen.findByRole("heading", { name: "Иван Поваров" });
    expect(
      screen.queryByText("Подписаться на автора"),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("Отписаться от автора")).not.toBeInTheDocument();
  });

  it("на чужом профиле кнопка подписки есть", async () => {
    renderWithQuery(renderPage(5));
    await screen.findByRole("heading", { name: "Иван Поваров" });
    expect(
      await screen.findByText("Подписаться на автора"),
    ).toBeInTheDocument();
  });

  it("запрос рецептов автора уходит с author=id профиля (в т.ч. свой)", async () => {
    renderWithQuery(renderPage(7));
    await screen.findByText("Круассаны с миндалем");
    const params = lastListRecipesCall();
    expect(params).toBeDefined();
    expect(params?.author).toBe(7);
  });

  it("свои рецепты рендерятся на своём профиле", async () => {
    renderWithQuery(renderPage(7));
    expect(
      await screen.findByText("Круассаны с миндалем"),
    ).toBeInTheDocument();
    expect(
      screen.queryByText("Здесь пока нет рецептов"),
    ).not.toBeInTheDocument();
  });

  it("пока профиль не загружен, кнопка подписки не мелькает на своём профиле", async () => {
    const resolvers: { profile?: (loaded: UserPublicOut) => void } = {};
    getUserMock.mockReset().mockReturnValue(
      new Promise<UserPublicOut>((resolve) => {
        resolvers.profile = resolve;
      }),
    );
    renderWithQuery(renderPage(7));
    // страница отрисовалась (теги грузятся независимо от профиля)
    await screen.findByText("Десерт");
    expect(
      screen.queryByText("Подписаться на автора"),
    ).not.toBeInTheDocument();
    resolvers.profile?.(profileAuthor);
    await screen.findByText("Круассаны с миндалем");
    expect(
      screen.queryByText("Подписаться на автора"),
    ).not.toBeInTheDocument();
  });

  it("пока профиль не загружен, у чужого кнопки нет; после загрузки появляется", async () => {
    const resolvers: { profile?: (loaded: UserPublicOut) => void } = {};
    getUserMock.mockReset().mockReturnValue(
      new Promise<UserPublicOut>((resolve) => {
        resolvers.profile = resolve;
      }),
    );
    renderWithQuery(renderPage(5));
    await screen.findByText("Десерт");
    expect(
      screen.queryByText("Подписаться на автора"),
    ).not.toBeInTheDocument();
    resolvers.profile?.(profileAuthor);
    expect(
      await screen.findByText("Подписаться на автора"),
    ).toBeInTheDocument();
  });
});

describe("User: блок «Почта» в личном кабинете", () => {
  beforeEach(() => {
    getUserMock.mockReset().mockResolvedValue(profileAuthor);
    // дефолтный слаг ТЗ: ряд фильтров показывает только дефолтные теги
    listTagsMock
      .mockReset()
      .mockResolvedValue([{ id: 4, name: "Десерт", slug: "dessert" }]);
    listRecipesMock
      .mockReset()
      .mockResolvedValue({ count: 1, page: { object_list: [recipe] } });
  });

  it("на своём профиле есть блок почты: статус и переключатель рассылок", async () => {
    renderWithQuery(renderPage(7));
    await screen.findByText("Круассаны с миндалем");
    expect(screen.getByText("Почта не подтверждена")).toBeInTheDocument();
    expect(screen.getByText("Рассылки о новых рецептах")).toBeInTheDocument();
  });

  it("на чужом профиле блока почты нет", async () => {
    renderWithQuery(renderPage(5));
    await screen.findByText("Круассаны с миндалем");
    expect(
      screen.queryByText("Почта не подтверждена"),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText("Рассылки о новых рецептах"),
    ).not.toBeInTheDocument();
  });
});
