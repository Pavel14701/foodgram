import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../../api/generated/types";
import { AuthContext } from "../../contexts";
import { queryKeys } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import { renderWithQuery } from "../../test/query-test";

const getRecipeMock = vi.fn();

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
    recipes: {
      getRecipe: (...args: unknown[]) => getRecipeMock(...args),
      getRecipeLink: vi.fn().mockResolvedValue({ link: "https://x.y/r" }),
      addFavorite: vi.fn().mockResolvedValue(undefined),
      removeFavorite: vi.fn().mockResolvedValue(undefined),
      addToShoppingCart: vi.fn().mockResolvedValue(undefined),
      removeFromShoppingCart: vi.fn().mockResolvedValue(undefined),
    },
  },
}));

const { SingleCard } = await import("./index");
const { SingleCardView } = await import("./single-card-view");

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

/** Роут с реальным :id: страница читает его через useParams. */
function renderCard(authContext: boolean | null = null): void {
  renderWithQuery(
    <MemoryRouter initialEntries={["/recipes/42"]}>
      <AuthContext.Provider value={authContext}>
        <Routes>
          <Route
            path="/recipes/:id"
            element={<SingleCard updateOrders={() => undefined} />}
          />
          <Route path="*" element={<p>не найдено</p>} />
        </Routes>
      </AuthContext.Provider>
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

  it("контент-блоки: отдельная полноширинная секция под шапкой, не внутри мета-колонки", async () => {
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
    // Секция блоков: не внутри мета-колонки правой колонки шапки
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

describe("SingleCardView: предпросмотр повторяет разметку страницы", () => {
  const actions = {
    onCopyLink: () => undefined,
    showFavorite: true,
    isFavorited: false,
    onToggleFavorite: () => undefined,
    showCart: true,
    isInShoppingCart: false,
    onToggleCart: () => undefined,
    showSubscribe: true,
    isSubscribed: false,
    onToggleSubscribe: () => undefined,
    editHref: "/recipes/42/edit",
  };

  /** Один и тот же рецепт в двух режимах одного компонента. */
  function renderView(mode: "page" | "preview"): HTMLElement {
    const { container } = render(
      <MemoryRouter>
        <SingleCardView
          mode={mode}
          image="https://example.com/kotlety.jpg"
          name="Котлеты по-домашнему"
          author={{ id: 7, name: "Иван Поваров", avatar: null }}
          tags={[{ id: 3, name: "Обед" }]}
          cookingTime={45}
          ingredientLines={["Фарш - 500 г"]}
          blocks={[
            {
              key: "block-1",
              kind: "text",
              text: "## Шаг 1\n\nЖарить",
              url: "",
              galleryUrls: [],
              layout: "normal",
            },
          ]}
          {...(mode === "page" ? { actions } : {})}
        />
      </MemoryRouter>,
    );
    return container;
  }

  it("шапка, H1, обложка, блоки и ингредиенты: те же классы, что на странице", () => {
    const page = renderView("page");
    const preview = renderView("preview");
    for (const suffix of [
      "single-card__header",
      "single-card__title",
      "single-card__image",
      "single-card__blocks",
      "ingredients__list",
    ]) {
      const pageClass =
        page.querySelector(`[class*="${suffix}"]`)?.className ?? "";
      const previewClass =
        preview.querySelector(`[class*="${suffix}"]`)?.className ?? "";
      expect(pageClass).not.toBe("");
      expect(previewClass).toBe(pageClass);
    }
    // Текст-блок рендерится внутри того же контейнера блоков
    const previewBlocks = preview.querySelector(
      '[class*="single-card__blocks"]',
    );
    expect(previewBlocks?.textContent).toContain("Шаг 1");
  });

  it("в превью нет мутаций: без кнопок, автор: не ссылка; на странице: ссылка", () => {
    const preview = renderView("preview");
    expect(
      preview.querySelector('[class*="single-card__buttons"]'),
    ).toBeNull();
    expect(preview.querySelector('[class*="btnsBox"]')).toBeNull();
    expect(preview.textContent).not.toContain("Добавить в покупки");
    expect(preview.textContent).not.toContain("Редактировать рецепт");
    expect(
      preview.querySelector('[class*="single-card__link"]')?.tagName,
    ).toBe("SPAN");
    // На странице автор остаётся ссылкой на профиль
    const page = renderView("page");
    expect(page.querySelector('[class*="single-card__link"]')?.tagName).toBe(
      "A",
    );
  });
});

describe("SingleCard: инвалидация зависимых запросов после мутаций флажков", () => {
  const favoriteListKey = queryKeys.recipes({ page: 1, is_favorited: 1 });
  const plainListKey = queryKeys.recipes({ page: 1 });
  const emptyList = { count: 0, page: { object_list: [] } };

  beforeEach(() => {
    getRecipeMock.mockReset().mockResolvedValue(recipe);
    // Мутации патчат и инвалидируют singleton из di/QueryProvider, а рендер
    // идёт на свежем клиенте renderWithQuery: состояние кэша проверяем
    // на singleton (см. регрессию "/cart пуст, пока не перезагрузишь").
    queryClient.clear();
  });

  it("«Добавить в покупки»: корзина и список избранного невалидированы, обычный список: нет", async () => {
    queryClient.setQueryData(queryKeys.cart(), emptyList);
    queryClient.setQueryData(favoriteListKey, emptyList);
    queryClient.setQueryData(plainListKey, {
      count: 1,
      page: { object_list: [recipe] },
    });

    renderCard(true);
    await screen.findByRole("heading", { level: 1 });
    await userEvent.click(screen.getByText("Добавить в покупки"));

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

  it("«В избранное»: список избранного невалидирован, корзина и обычный список: нет", async () => {
    queryClient.setQueryData(queryKeys.cart(), emptyList);
    queryClient.setQueryData(favoriteListKey, emptyList);
    queryClient.setQueryData(plainListKey, {
      count: 1,
      page: { object_list: [recipe] },
    });

    renderCard(true);
    await screen.findByRole("heading", { level: 1 });
    const likeButton = document.querySelector(
      '[data-tooltip-content="Добавить в избранное"]',
    );
    if (!(likeButton instanceof HTMLElement)) {
      throw new Error("не найдена кнопка «в избранное»");
    }
    await userEvent.click(likeButton);

    await waitFor(() => {
      expect(queryClient.getQueryState(favoriteListKey)?.isInvalidated).toBe(
        true,
      );
    });
    expect(queryClient.getQueryState(queryKeys.cart())?.isInvalidated).toBe(
      false,
    );
    expect(queryClient.getQueryState(plainListKey)?.isInvalidated).toBe(false);
  });
});

describe("SingleCard: доступные имена кнопок", () => {
  beforeEach(() => {
    getRecipeMock.mockReset().mockResolvedValue(recipe);
  });

  it("иконки-кнопки шапки имеют доступные имена", async () => {
    renderCard(true);
    await screen.findByRole("heading", { level: 1 });
    expect(
      screen.getByRole("button", { name: "Скопировать ссылку на рецепт" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Добавить в избранное" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Подписаться на автора" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Добавить в покупки" }),
    ).toBeInTheDocument();
  });

  it("рецепт в списке покупок: кнопка читается как «В списке покупок»", async () => {
    getRecipeMock.mockReset().mockResolvedValue({
      ...recipe,
      is_in_shopping_cart: true,
    });
    renderCard(true);
    await screen.findByRole("heading", { level: 1 });
    expect(
      screen.getByRole("button", { name: "В списке покупок" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Рецепт добавлен")).toBeNull();
  });
});
