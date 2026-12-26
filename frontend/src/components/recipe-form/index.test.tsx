import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { RecipeDetailOut } from "../../api";
import { renderWithQuery } from "../../test/query-test";

const listTagsMock = vi.fn();
const createTagMock = vi.fn();
const listRecipesMock = vi.fn();
const searchIngredientsMock = vi.fn();
const createIngredientMock = vi.fn();
const createRecipeMock = vi.fn();
const updateRecipeMock = vi.fn();
const getRecipeMock = vi.fn();
const uploadAttachmentMock = vi.fn();

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError — стаб нужен в моке
  ApiError: class ApiError extends Error {},
  ATTACHMENT_IMAGE_CONTENT_TYPES: [
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/avif",
  ],
  ATTACHMENT_VIDEO_CONTENT_TYPES: ["video/mp4", "video/webm"],
  MAX_ATTACHMENT_IMAGE_BYTES: 10 * 1024 * 1024,
  MAX_ATTACHMENT_VIDEO_BYTES: 100 * 1024 * 1024,
  isVideoContentType: (candidate: string) =>
    candidate === "video/mp4" || candidate === "video/webm",
  uploadKeyFromUrl: (url: string) => {
    try {
      return new URL(url).pathname.replace(/^\/+/, "");
    } catch {
      return null;
    }
  },
  api: {
    tags: {
      listTags: () => listTagsMock(),
      createTag: (...args: unknown[]) => createTagMock(...args),
    },
    ingredients: {
      searchIngredients: (...args: unknown[]) =>
        searchIngredientsMock(...args),
      createIngredient: (...args: unknown[]) => createIngredientMock(...args),
    },
    uploads: {
      uploadAttachment: (...args: unknown[]) => uploadAttachmentMock(...args),
    },
    recipes: {
      listRecipes: (...args: unknown[]) => listRecipesMock(...args),
      createRecipe: (...args: unknown[]) => createRecipeMock(...args),
      updateRecipe: (...args: unknown[]) => updateRecipeMock(...args),
      getRecipe: (...args: unknown[]) => getRecipeMock(...args),
      deleteRecipe: vi.fn().mockResolvedValue(undefined),
    },
  },
}));

const { RecipeForm } = await import("./index");

const TAGS = [
  { id: 1, name: "Обед", slug: "обед" },
  { id: 2, name: "Завтрак", slug: "завтрак" },
];

function renderForm(props: Parameters<typeof RecipeForm>[0]): void {
  renderWithQuery(
    <MemoryRouter initialEntries={["/recipes/create"]}>
      <Routes>
        <Route path="/recipes/create" element={<RecipeForm {...props} />} />
        <Route path="/recipes/:id" element={<p>Страница рецепта</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

async function addIngredient(name: string, amount: string): Promise<void> {
  await userEvent.type(screen.getByLabelText("Ингредиенты"), name);
  const suggestion = await screen.findByText(name);
  await userEvent.click(suggestion);
  const amountBlock = screen.getByText(/в количестве/).closest("div");
  if (amountBlock === null) {
    throw new Error("не найден блок количества");
  }
  await userEvent.type(
    within(amountBlock as HTMLElement).getByPlaceholderText("0"),
    amount,
  );
  await userEvent.click(screen.getByText("Добавить ингредиент"));
}

describe("RecipeForm (mode=create)", () => {
  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue(TAGS);
    createTagMock.mockReset();
    searchIngredientsMock
      .mockReset()
      .mockImplementation((params?: { name?: string }) =>
        Promise.resolve({
          page: {
            object_list:
              params?.name === "Флёрдоранж"
                ? []
                : [
                    { id: 5, name: "Мука", measurement_unit: "г" },
                    { id: 6, name: "Сахар", measurement_unit: "г" },
                  ],
          },
        }),
      );
    createIngredientMock.mockReset();
    uploadAttachmentMock.mockReset();
    createRecipeMock.mockReset().mockResolvedValue({ id: 42 });
    renderForm({ mode: "create" });
  });

  it("пустой ингредиент отклоняется с инлайн-ошибкой", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("Добавить ингредиент"));
    expect(screen.getByText("Ингредиент не выбран")).toBeInTheDocument();
    expect(createRecipeMock).not.toHaveBeenCalled();
  });

  it("выбранный ингредиент попадает в список и в payload", async () => {
    await screen.findByText("Теги");
    await userEvent.type(screen.getByLabelText("Название рецепта"), "Блины");
    await addIngredient("Мука", "200");
    expect(screen.getByText("Мука")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Время приготовления"), "30");
    await userEvent.type(
      screen.getByPlaceholderText("Опишите действия"),
      "Жарить",
    );
    const file = new File(["abc"], "photo.jpg", { type: "image/jpeg" });
    const fileInput = document.querySelector('input[type="file"]');
    if (fileInput === null) {
      throw new Error("не найден file input");
    }
    await userEvent.upload(fileInput as HTMLElement, file);
    await userEvent.click(
      screen.getByRole("button", { name: "Создать рецепт" }),
    );
    expect(createRecipeMock).toHaveBeenCalledTimes(1);
    const firstCreateCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    const payload = firstCreateCall[0];
    expect(payload["name"]).toBe("Блины");
    expect(payload["cooking_time"]).toBe(30);
    expect(payload["tags"]).toEqual(["обед", "завтрак"]);
    expect(payload["ingredients"]).toEqual([{ id: 5, amount: 200 }]);
    expect(payload["file"]).toBeInstanceOf(File);
    expect(await screen.findByText("Страница рецепта")).toBeInTheDocument();
  });

  it("выключенный тег не попадает в payload", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("Завтрак"));
    await userEvent.type(screen.getByLabelText("Название рецепта"), "Блины");
    await addIngredient("Мука", "100");
    await userEvent.type(screen.getByLabelText("Время приготовления"), "15");
    await userEvent.type(
      screen.getByPlaceholderText("Опишите действия"),
      "Жарить",
    );
    const file = new File(["abc"], "photo.jpg", { type: "image/jpeg" });
    const fileInput = document.querySelector('input[type="file"]');
    if (fileInput === null) {
      throw new Error("не найден file input");
    }
    await userEvent.upload(fileInput as HTMLElement, file);
    await userEvent.click(
      screen.getByRole("button", { name: "Создать рецепт" }),
    );
    const tagCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    expect(tagCall[0]["tags"]).toEqual(["обед"]);
  });

  it("новый тег создаётся через API и его slug попадает в payload", async () => {
    await screen.findByText("Теги");
    createTagMock.mockResolvedValue({
      id: 3,
      name: "Постное",
      slug: "postnoe",
    });
    await userEvent.type(screen.getByLabelText("Новый тег"), "Постное");
    await userEvent.click(screen.getByText("Добавить"));
    // чип нового тега появился и выбран
    await screen.findByText("Постное");
    expect(createTagMock).toHaveBeenCalledWith({ name: "Постное" });

    await userEvent.type(screen.getByLabelText("Название рецепта"), "Блины");
    await addIngredient("Мука", "200");
    await userEvent.type(screen.getByLabelText("Время приготовления"), "30");
    await userEvent.type(
      screen.getByPlaceholderText("Опишите действия"),
      "Жарить",
    );
    const file = new File(["abc"], "photo.jpg", { type: "image/jpeg" });
    const fileInput = document.querySelector('input[type="file"]');
    if (fileInput === null) {
      throw new Error("не найден file input");
    }
    await userEvent.upload(fileInput as HTMLElement, file);
    await userEvent.click(
      screen.getByRole("button", { name: "Создать рецепт" }),
    );
    const createCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    expect(createCall[0]["tags"]).toEqual(["обед", "завтрак", "postnoe"]);
  });

  it("дубликат тега не создаёт второй чип и не дёргает API", async () => {
    await screen.findByText("Теги");
    await userEvent.type(screen.getByLabelText("Новый тег"), "обед");
    await userEvent.click(screen.getByText("Добавить"));
    expect(createTagMock).not.toHaveBeenCalled();
    // чип «Обед» по-прежнему один
    expect(screen.getAllByText("Обед")).toHaveLength(1);
  });

  it("не найденный ингредиент создаётся инлайн и подставляется в селект", async () => {
    await screen.findByText("Теги");
    createIngredientMock.mockResolvedValue({
      id: 9,
      name: "Флёрдоранж",
      measurement_unit: "мл",
    });
    await userEvent.type(screen.getByLabelText("Ингредиенты"), "Флёрдоранж");
    await userEvent.click(screen.getByText("Добавить «Флёрдоранж»"));
    await userEvent.type(
      screen.getByLabelText(/Единица измерения для «Флёрдоранж»/),
      "мл",
    );
    await userEvent.click(screen.getByText("Создать и выбрать"));
    // подставился в селект (значение инпута, не текстовый узел)
    await screen.findByDisplayValue("Флёрдоранж");
    expect(createIngredientMock).toHaveBeenCalledWith({
      name: "Флёрдоранж",
      measurement_unit: "мл",
    });
    // дальше обычный флоу с количеством
    const amountBlock = screen.getByText(/в количестве/).closest("div");
    if (amountBlock === null) {
      throw new Error("не найден блок количества");
    }
    await userEvent.type(
      within(amountBlock as HTMLElement).getByPlaceholderText("0"),
      "50",
    );
    await userEvent.click(screen.getByText("Добавить ингредиент"));
    expect(screen.getByText("Флёрдоранж")).toBeInTheDocument();
  });

  it("объединение двух ингредиентов в вариацию — общая group в payload", async () => {
    await screen.findByText("Теги");
    await userEvent.type(screen.getByLabelText("Название рецепта"), "Блины");
    await addIngredient("Мука", "200");
    await addIngredient("Сахар", "50");
    const flourChip = screen.getByText("Мука").closest("div");
    const sugarChip = screen.getByText("Сахар").closest("div");
    if (flourChip === null || sugarChip === null) {
      throw new Error("не найдены чипы ингредиентов");
    }
    await userEvent.click(within(flourChip as HTMLElement).getByText("или"));
    await userEvent.click(within(sugarChip as HTMLElement).getByText("или"));
    await userEvent.click(screen.getByText(/Объединить как альтернативы/));
    await userEvent.type(screen.getByLabelText("Время приготовления"), "30");
    await userEvent.type(
      screen.getByPlaceholderText("Опишите действия"),
      "Жарить",
    );
    const file = new File(["abc"], "photo.jpg", { type: "image/jpeg" });
    const fileInput = document.querySelector('input[type="file"]');
    if (fileInput === null) {
      throw new Error("не найден file input");
    }
    await userEvent.upload(fileInput as HTMLElement, file);
    await userEvent.click(
      screen.getByRole("button", { name: "Создать рецепт" }),
    );
    const createCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    const ingredients = createCall[0]["ingredients"] as {
      id: number;
      amount: number;
      group?: string;
    }[];
    expect(ingredients).toHaveLength(2);
    const group = ingredients[0]?.group;
    expect(group).toBeDefined();
    expect(ingredients[1]?.group).toBe(group);
  });
});

describe("RecipeForm (mode=edit)", () => {
  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue(TAGS);
    const savedRecipe: RecipeDetailOut = {
      id: 7,
      name: "Борщ",
      image: "https://example.com/old.jpg",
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
          id: 5,
          name: "Мука",
          measurement_unit: "г",
          amount: 300,
          alternatives: [],
        },
        {
          id: 7,
          name: "Сливки",
          measurement_unit: "мл",
          amount: 200,
          alternatives: [
            { id: 8, name: "Сметана", measurement_unit: "г", amount: 200 },
          ],
        },
      ],
      attachments: [],
      is_favorited: false,
      is_in_shopping_cart: false,
    };
    getRecipeMock.mockReset().mockResolvedValue(savedRecipe);
    updateRecipeMock.mockReset().mockResolvedValue(savedRecipe);
    renderWithQuery(
      <MemoryRouter initialEntries={["/recipes/7/edit"]}>
        <Routes>
          <Route
            path="/recipes/7/edit"
            element={<RecipeForm mode="edit" recipeId={7} />}
          />
          <Route path="/recipes/7" element={<p>Страница рецепта</p>} />
        </Routes>
      </MemoryRouter>,
    );
  });

  it("префиллит поля из сохранённого рецепта", async () => {
    expect(await screen.findByDisplayValue("Борщ")).toBeInTheDocument();
    expect(await screen.findByDisplayValue("60")).toBeInTheDocument();
    expect(await screen.findByDisplayValue("Варить час")).toBeInTheDocument();
    expect(await screen.findByText("Мука")).toBeInTheDocument();
    // вариация «Сливки или Сметана» разворачивается в два чипа
    expect(await screen.findByText("Сливки")).toBeInTheDocument();
    expect(screen.getByText("Сметана")).toBeInTheDocument();
    // выбранный тег — "Обед" (id 1), "Завтрак" не выбран
    expect(getRecipeMock).toHaveBeenCalledWith(7);
  });

  it("сохранение вызывает updateRecipe с payload", async () => {
    await screen.findByText("Мука");
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    expect(updateRecipeMock).toHaveBeenCalledTimes(1);
    const updateCall = updateRecipeMock.mock.calls[0] as unknown as [
      number,
      Record<string, unknown>,
    ];
    const recipeId = updateCall[0];
    const payload = updateCall[1];
    expect(recipeId).toBe(7);
    expect(payload["name"]).toBe("Борщ");
    expect(payload["cooking_time"]).toBe(60);
    expect(payload["tags"]).toEqual(["обед"]);
    const ingredients = payload["ingredients"] as {
      id: number;
      amount: number;
      group?: string;
    }[];
    expect(ingredients[0]).toEqual({ id: 5, amount: 300 });
    // «Сливки или Сметана» уходят с одной общей group
    const grouped = ingredients.slice(1);
    expect(grouped).toHaveLength(2);
    const group = grouped[0]?.group;
    expect(group).toBeDefined();
    expect(grouped[1]?.group).toBe(group);
    // файл не менялся — image не перезаливается
    expect(payload["file"]).toBeUndefined();
    expect(await screen.findByText("Страница рецепта")).toBeInTheDocument();
  });
});
