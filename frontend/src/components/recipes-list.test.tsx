import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { act, useEffect } from "react";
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
import type { components } from "../api/generated/types";
import { AuthContext } from "../contexts";
import { queryKeys } from "../di/query-cache";
import { queryClient } from "../di/QueryProvider";
import { renderWithQuery } from "../test/query-test";

const listTagsMock = vi.fn();
const listRecipesMock = vi.fn();

vi.mock("../api", () => ({
  // configs/errors делает instanceof ApiError: стаб нужен в моке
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
  blocks: [],
  is_favorited: false,
  is_in_shopping_cart: false,
};

/** Дефолтные теги ТЗ (порядок в каталоге от API: ряд строит по сиду). */
const breakfast = { id: 2, name: "Завтрак", slug: "breakfast" };
const lunch = { id: 1, name: "Обед", slug: "lunch" };

/** Каталог с "мусорными" пользовательскими тегами, как на скрине жалобы. */
const fullCatalog = [
  { id: 6, name: "Выфвф", slug: "vyfvf" },
  lunch,
  { id: 3, name: "Ужин", slug: "dinner" },
  breakfast,
  { id: 4, name: "Десерт", slug: "dessert" },
  { id: 5, name: "Напиток", slug: "drink" },
  { id: 7, name: "ВыфывфВ", slug: "vyfyvf" },
];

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

/** count с запасом страниц: пагинация рендерится и по ней можно кликать. */
function mockManyRecipes(): void {
  listRecipesMock.mockResolvedValue({
    count: 20,
    page: { object_list: [recipe] },
  });
}

function renderList(
  initialEntry = "/recipes",
  authContext: boolean | null = null,
): void {
  renderWithQuery(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthContext.Provider value={authContext}>
        <LocationProbe />
        <RecipesList title="Рецепты" updateOrders={() => undefined} />
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

/** Ряд фильтров тегов (пилюли + поиск): отдельный контейнер. */
function getTagRow(): HTMLElement {
  const row = document.querySelector(".tagRow");
  if (!(row instanceof HTMLElement)) {
    throw new Error("не найден ряд фильтров тегов");
  }
  return row;
}

/** Комбинированный инпут поиска тега. */
function getSearchInput(): HTMLElement {
  const input = screen.getByLabelText("Поиск тега");
  if (!(input instanceof HTMLElement)) {
    throw new Error("не найден поиск тега");
  }
  return input;
}

/**
 * Открывает дропдаун поиска: ввод + ожидание debounce 200 мс на реальных
 * таймерах. Фейковые таймеры применяются только в тесте debounce -
 * userEvent.type под vi.useFakeTimers() зависает в этой связке.
 */
async function openSearchDropdown(
  user: ReturnType<typeof userEvent.setup>,
  query: string,
): Promise<void> {
  await user.type(getSearchInput(), query);
  await screen.findByRole("listbox");
}

function lastListRecipesCall(): ListRecipesParams | undefined {
  const calls = listRecipesMock.mock.calls as unknown as [ListRecipesParams][];
  return calls.at(-1)?.[0];
}

function tagsParam(): string | null {
  return new URLSearchParams(currentLocation?.search ?? "").get("tags");
}

describe("RecipesList", () => {
  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue([lunch, breakfast]);
    listRecipesMock
      .mockReset()
      .mockResolvedValue({ count: 1, page: { object_list: [recipe] } });
  });

  it("загружает теги и рецепты, рендерит карточки", async () => {
    renderList();
    expect(await screen.findByText("Борщ")).toBeInTheDocument();
    const row = getTagRow();
    expect(within(row).getByText("Обед")).toBeInTheDocument();
    expect(within(row).getByText("Завтрак")).toBeInTheDocument();
    expect(listTagsMock).toHaveBeenCalledTimes(1);
    expect(listRecipesMock).toHaveBeenCalled();
  });

  it("выключение тега перезапрашивает список с фильтром", async () => {
    renderList();
    await screen.findByText("Борщ");
    await userEvent.click(within(getTagRow()).getByText("Обед"));
    const lastCall = lastListRecipesCall();
    expect(lastCall).toBeDefined();
    if (lastCall === undefined) {
      throw new Error("listRecipes не вызван");
    }
    expect(lastCall.tags).toEqual(["breakfast"]);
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

describe("RecipesList: страница и теги в URL", () => {
  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue([lunch, breakfast]);
    listRecipesMock
      .mockReset()
      .mockResolvedValue({ count: 1, page: { object_list: [recipe] } });
    currentLocation = undefined;
  });

  it("глубокая ссылка ?page=3 запрашивает страницу 3, пагинация активна на 3", async () => {
    mockManyRecipes();
    renderList("/recipes?page=3");
    await screen.findByText("Борщ");
    expect(lastListRecipesCall()?.page).toBe(3);
    expect(screen.getByText("3")).toHaveClass("paginationItemActive");
  });

  it("при монтировании scrollTo не вызывается", async () => {
    mockManyRecipes();
    const scrollToSpy = vi
      .spyOn(window, "scrollTo")
      .mockReturnValue(undefined);
    renderList("/recipes?page=3");
    await screen.findByText("Борщ");
    expect(scrollToSpy).not.toHaveBeenCalled();
    scrollToSpy.mockRestore();
  });

  it("клик по «2» пишет ?page=2 в URL и скроллит наверх", async () => {
    mockManyRecipes();
    const scrollToSpy = vi
      .spyOn(window, "scrollTo")
      .mockReturnValue(undefined);
    renderList("/recipes");
    await screen.findByText("Борщ");
    await userEvent.click(screen.getByText("2"));
    expect(currentLocation?.search).toBe("?page=2");
    expect(scrollToSpy).toHaveBeenCalledTimes(1);
    expect(scrollToSpy).toHaveBeenCalledWith(0, 0);
    expect(lastListRecipesCall()?.page).toBe(2);
    scrollToSpy.mockRestore();
  });

  it("выключение тега пишет tags в URL и сбрасывает page в 1", async () => {
    mockManyRecipes();
    renderList("/recipes?page=2");
    await screen.findByText("Борщ");
    await userEvent.click(within(getTagRow()).getByText("Обед"));
    expect(tagsParam()).toBe("breakfast");
    expect(currentLocation?.search).not.toContain("page");
    expect(lastListRecipesCall()?.tags).toEqual(["breakfast"]);
    expect(lastListRecipesCall()?.page).toBe(1);
  });

  it("глубокая ссылка ?tags=... задаёт начальное состояние чекбоксов", async () => {
    mockManyRecipes();
    renderList("/recipes?tags=breakfast");
    await screen.findByText("Борщ");
    const row = getTagRow();
    expect(within(row).getByText("Завтрак")).toHaveClass("checkbox_active");
    expect(within(row).getByText("Обед")).not.toHaveClass("checkbox_active");
    expect(lastListRecipesCall()?.tags).toEqual(["breakfast"]);
    expect(lastListRecipesCall()?.page).toBe(1);
  });

  it("включение всех тегов убирает tags из URL (дефолт «все включены»)", async () => {
    mockManyRecipes();
    renderList("/recipes?tags=breakfast");
    await screen.findByText("Борщ");
    // "Обед" выключен глубокой ссылкой, клик включает его: выбор совпал
    // с дефолтом "все включены", параметр больше не нужен
    await userEvent.click(within(getTagRow()).getByText("Обед"));
    expect(tagsParam()).toBeNull();
    expect(lastListRecipesCall()?.tags).toBeUndefined();
  });

  it("выключение последнего включённого тега оставляет пустой tags", async () => {
    mockManyRecipes();
    renderList("/recipes?tags=breakfast");
    await screen.findByText("Борщ");
    // "Завтрак" включён, клик выключает его: ни один не включён,
    // параметр остаётся (пустое значение = "включено ноль тегов")
    await userEvent.click(within(getTagRow()).getByText("Завтрак"));
    expect(tagsParam()).toBe("");
    expect(lastListRecipesCall()?.tags).toEqual([]);
  });

  it("после возврата назад страница восстанавливается из URL", async () => {
    mockManyRecipes();
    renderWithQuery(
      <MemoryRouter initialEntries={["/recipes?page=2"]}>
        <LocationProbe />
        <Routes>
          <Route
            path="/recipes"
            element={
              <>
                <RecipesList title="Рецепты" updateOrders={() => undefined} />
                <Link to="/other">Открыть рецепт</Link>
              </>
            }
          />
          <Route path="/other" element={<BackButton />} />
        </Routes>
      </MemoryRouter>,
    );
    await screen.findByText("Борщ");
    expect(lastListRecipesCall()?.page).toBe(2);
    await userEvent.click(screen.getByText("Открыть рецепт"));
    expect(currentLocation?.pathname).toBe("/other");
    await userEvent.click(screen.getByText("Назад"));
    expect(currentLocation?.search).toBe("?page=2");
    // данные страницы 2 в кэше TanStack (staleTime 30с): рендер мгновенный
    expect(await screen.findByText("Борщ")).toBeInTheDocument();
    expect(screen.getByText("2")).toHaveClass("paginationItemActive");
    expect(lastListRecipesCall()?.page).toBe(2);
  });
});

describe("RecipesList: ряд фильтров: только дефолтные теги ТЗ", () => {
  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue(fullCatalog);
    listRecipesMock
      .mockReset()
      .mockResolvedValue({ count: 1, page: { object_list: [recipe] } });
    currentLocation = undefined;
  });

  it("каталог с пользовательскими тегами: в ряду 5 дефолтов в порядке сида, мусора нет", async () => {
    renderList();
    await screen.findByText("Борщ");
    const row = getTagRow();
    // порядок сида: breakfast, lunch, dinner, dessert, drink
    expect(row.textContent).toBe("ЗавтракОбедУжинДесертНапиток");
    expect(within(row).queryByText("Выфвф")).toBeNull();
    expect(within(row).queryByText("ВыфывфВ")).toBeNull();
    // без параметра фильтр не пишется: список не отфильтрован
    expect(lastListRecipesCall()?.tags).toBeUndefined();
  });

  it("пользовательские теги каталога не попадают в ряд даже после переключения дефолта", async () => {
    renderList();
    await screen.findByText("Борщ");
    await userEvent.click(within(getTagRow()).getByText("Обед"));
    const row = getTagRow();
    expect(within(row).queryByText("Выфвф")).toBeNull();
    expect(tagsParam()).toBe("breakfast,dinner,dessert,drink");
  });

  it("?tags=foo: не-дефолтный слаг параметра появляется пилюлей (назад/поделиться)", async () => {
    mockManyRecipes();
    renderList("/recipes?tags=foo");
    await screen.findByText("Борщ");
    const row = getTagRow();
    expect(within(row).getByText("foo")).toBeInTheDocument();
    expect(
      within(row).getByRole("button", { name: "Убрать тег foo" }),
    ).toBeInTheDocument();
    expect(lastListRecipesCall()?.tags).toEqual(["foo"]);
  });

  it("крестик убирает добавленный тег из ряда и из ?tags=", async () => {
    mockManyRecipes();
    renderList("/recipes?tags=breakfast,foo");
    await screen.findByText("Борщ");
    const row = getTagRow();
    expect(within(row).getByText("foo")).toBeInTheDocument();
    await userEvent.click(
      within(row).getByRole("button", { name: "Убрать тег foo" }),
    );
    expect(tagsParam()).toBe("breakfast");
    expect(within(row).queryByText("foo")).toBeNull();
    expect(lastListRecipesCall()?.tags).toEqual(["breakfast"]);
  });
});

describe("RecipesList: поиск тега", () => {
  beforeEach(() => {
    listTagsMock
      .mockReset()
      .mockResolvedValue([
        lunch,
        breakfast,
        { id: 6, name: "Выфвф", slug: "vyfvf" },
        { id: 7, name: "ВыфывфВ", slug: "vyfyvf" },
      ]);
    listRecipesMock
      .mockReset()
      .mockResolvedValue({ count: 1, page: { object_list: [recipe] } });
    currentLocation = undefined;
  });

  it("ввод открывает дропдаун с результатами; клик добавляет пилюлю и пишет URL", async () => {
    const user = userEvent.setup();
    renderList();
    await screen.findByText("Борщ");
    await openSearchDropdown(user, "выф");
    const listbox = screen.getByRole("listbox");
    expect(
      within(listbox).getByRole("option", { name: "Выфвф" }),
    ).toBeInTheDocument();
    expect(
      within(listbox).getByRole("option", { name: "ВыфывфВ" }),
    ).toBeInTheDocument();
    // комбинированный инпут раскрыт
    expect(getSearchInput()).toHaveAttribute("aria-expanded", "true");
    await user.click(within(listbox).getByRole("option", { name: "Выфвф" }));
    expect(tagsParam()).toBe("breakfast,lunch,vyfvf");
    const row = getTagRow();
    expect(within(row).getByText("Выфвф")).toBeInTheDocument();
    expect(
      within(row).getByRole("button", { name: "Убрать тег Выфвф" }),
    ).toBeInTheDocument();
    expect(getSearchInput()).toHaveValue("");
    expect(lastListRecipesCall()?.tags).toEqual([
      "breakfast",
      "lunch",
      "vyfvf",
    ]);
  });

  it("debounce 200 мс: дропдаун открывается после паузы, ввод сбрасывает таймер", async () => {
    // userEvent под фейковыми таймерами зависает: только fireEvent
    renderList();
    await screen.findByText("Борщ");
    const input = getSearchInput();
    vi.useFakeTimers();
    try {
      fireEvent.change(
        input,
        // eslint-disable-next-line id-denylist -- имя свойства события change
        { target: { value: "в" } },
      );
      // сразу после ввода дропдауна нет
      expect(screen.queryByRole("listbox")).toBeNull();
      act(() => {
        vi.advanceTimersByTime(100);
      });
      fireEvent.change(
        input,
        // eslint-disable-next-line id-denylist -- имя свойства события change
        { target: { value: "вы" } },
      );
      // таймер перезапущен: 200 мс с первого ввода истекли,
      // но 100 мс с последнего: мало
      act(() => {
        vi.advanceTimersByTime(100);
      });
      expect(screen.queryByRole("listbox")).toBeNull();
      act(() => {
        vi.advanceTimersByTime(100);
      });
      expect(screen.getByRole("listbox")).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("Enter добавляет первый результат", async () => {
    const user = userEvent.setup();
    renderList();
    await screen.findByText("Борщ");
    await openSearchDropdown(user, "выф");
    await user.keyboard("{Enter}");
    expect(tagsParam()).toBe("breakfast,lunch,vyfvf");
    expect(lastListRecipesCall()?.tags).toEqual([
      "breakfast",
      "lunch",
      "vyfvf",
    ]);
  });

  it("стрелки вверх/вниз перемещают подсветку, Enter добавляет выбранное", async () => {
    const user = userEvent.setup();
    renderList();
    await screen.findByText("Борщ");
    await openSearchDropdown(user, "выф");
    const firstOption = screen.getByRole("option", { name: "Выфвф" });
    const secondOption = screen.getByRole("option", { name: "ВыфывфВ" });
    expect(firstOption).toHaveAttribute("aria-selected", "false");
    await user.keyboard("{ArrowDown}");
    expect(firstOption).toHaveAttribute("aria-selected", "true");
    expect(getSearchInput()).toHaveAttribute(
      "aria-activedescendant",
      expect.stringContaining("option-0"),
    );
    await user.keyboard("{ArrowDown}");
    expect(secondOption).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{Enter}");
    expect(tagsParam()).toBe("breakfast,lunch,vyfyvf");
  });

  it("Esc и клик мимо закрывают дропдаун", async () => {
    const user = userEvent.setup();
    renderList();
    await screen.findByText("Борщ");
    await openSearchDropdown(user, "выф");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(getSearchInput()).toHaveAttribute("aria-expanded", "false");
    // повторный ввод снова открывает
    await openSearchDropdown(user, "ыф");
    await user.click(document.body);
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("нет совпадений: «Ничего не найдено»", async () => {
    const user = userEvent.setup();
    renderList();
    await screen.findByText("Борщ");
    await openSearchDropdown(user, "суп");
    expect(screen.getByText("Ничего не найдено")).toBeInTheDocument();
    expect(screen.queryByRole("option")).toBeNull();
  });

  it("не больше 8 результатов и без тегов, уже в ряду", async () => {
    const many = Array.from({ length: 12 }, (_unused, index) => ({
      id: index + 10,
      name: `Каша ${String(index + 1)}`,
      slug: `kasha-${String(index + 1)}`,
    }));
    listTagsMock.mockReset().mockResolvedValue([...many, lunch, breakfast]);
    const user = userEvent.setup();
    renderList();
    await screen.findByText("Борщ");
    await openSearchDropdown(user, "каша");
    expect(screen.getAllByRole("option")).toHaveLength(8);
    // дефолтные теги ряда в выдаче не участвуют
    expect(screen.queryByRole("option", { name: "Обед" })).toBeNull();
  });

  it("добавление тега из поиска сбрасывает страницу в 1", async () => {
    mockManyRecipes();
    const user = userEvent.setup();
    renderList("/recipes?page=3");
    await screen.findByText("Борщ");
    await openSearchDropdown(user, "выф");
    await user.click(
      within(screen.getByRole("listbox")).getByRole("option", {
        name: "Выфвф",
      }),
    );
    expect(currentLocation?.search).not.toContain("page");
    expect(lastListRecipesCall()?.page).toBe(1);
  });
});

describe("RecipesList: пустые теги", () => {
  it("рендерится без тегов без падений, в ряду только поиск", async () => {
    listTagsMock.mockReset().mockResolvedValue([]);
    renderList();
    await screen.findByText("Рецепты");
    const row = getTagRow();
    expect(within(row).queryByText("Обед")).toBeNull();
    expect(screen.getByLabelText("Поиск тега")).toBeInTheDocument();
    expect(listTagsMock).toHaveBeenCalledTimes(1);
  });
});

describe("RecipesList: инвалидация зависимых запросов после мутаций флажков", () => {
  const favoriteListKey = queryKeys.recipes({ page: 1, is_favorited: 1 });
  const plainListKey = queryKeys.recipes({ page: 1 });
  const emptyList = { count: 0, page: { object_list: [] } };

  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue([]);
    listRecipesMock
      .mockReset()
      .mockResolvedValue({ count: 1, page: { object_list: [recipe] } });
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

    renderList("/recipes", true);
    await screen.findByText("Борщ");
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

    renderList("/recipes", true);
    await screen.findByText("Борщ");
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
