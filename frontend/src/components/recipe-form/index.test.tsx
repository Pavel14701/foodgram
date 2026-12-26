import { screen, waitFor, within } from "@testing-library/react";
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
        <Route path="/recipes/:id/edit" element={<RecipeForm {...props} />} />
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

/** Элемент по индексу с явной проверкой (без `!` и `as`). */
function elementAt(
  elements: readonly HTMLElement[],
  position: number,
  message: string,
): HTMLElement {
  const element = elements[position];
  if (element === undefined) {
    throw new Error(message);
  }
  return element;
}

/** Базовые поля (название, ингредиент, время, обложка) до блоков. */
async function fillBaseFields(): Promise<void> {
  await screen.findByText("Теги");
  await userEvent.type(screen.getByLabelText("Название рецепта"), "Блины");
  await addIngredient("Мука", "200");
  await userEvent.type(screen.getByLabelText("Время приготовления"), "30");
  const coverFile = new File(["abc"], "cover.jpg", { type: "image/jpeg" });
  const coverInput = document.querySelector('input[type="file"]');
  if (coverInput === null) {
    throw new Error("не найден input обложки");
  }
  await userEvent.upload(coverInput as HTMLElement, coverFile);
}

/** Новый текст-блок с текстом; возвращает textarea этого блока. */
async function addTextBlock(text: string): Promise<void> {
  await userEvent.click(screen.getByText("+ Текст"));
  const textareas = screen.getAllByPlaceholderText("Текст блока");
  const textarea = textareas.at(-1);
  if (textarea === undefined) {
    throw new Error("не найдена textarea блока");
  }
  await userEvent.type(textarea, text);
}

/** input[type=file] внутри блока по тексту кнопки-лейбла. */
function blockFileInput(buttonText: string): HTMLInputElement {
  const label = screen.getByText(buttonText).closest("label");
  if (label === null) {
    throw new Error(`не найден лейбл «${buttonText}»`);
  }
  const input = label.querySelector('input[type="file"]');
  if (input === null) {
    throw new Error(`не найден file input у «${buttonText}»`);
  }
  return input as HTMLInputElement;
}

/** Ждёт завершения загрузки вложения (мок резолвится сразу). */
async function waitUploadsDone(): Promise<void> {
  await waitFor(() => {
    expect(screen.queryByText(/загрузка \d+%/)).toBeNull();
    expect(screen.queryByText(/%\s*$/)).toBeNull();
  });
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

  it("выбранный ингредиент и текст-блок попадают в payload", async () => {
    await fillBaseFields();
    await addTextBlock("Жарить на масле");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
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
    expect(payload["blocks"]).toEqual([
      { kind: "text", text: "Жарить на масле" },
    ]);
    // Полей text/attachments в payload больше нет.
    expect(payload["text"]).toBeUndefined();
    expect(payload["attachments"]).toBeUndefined();
    expect(await screen.findByText("Страница рецепта")).toBeInTheDocument();
  });

  it("выключенный тег не попадает в payload", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("Завтрак"));
    await fillBaseFields();
    await addTextBlock("Жарить");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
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

    await fillBaseFields();
    await addTextBlock("Жарить");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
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
    const coverInput = document.querySelector('input[type="file"]');
    if (coverInput === null) {
      throw new Error("не найден input обложки");
    }
    await userEvent.upload(
      coverInput as HTMLElement,
      new File(["abc"], "cover.jpg", { type: "image/jpeg" }),
    );
    await addTextBlock("Жарить");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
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

  it("блоки добавляются и удаляются", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("+ Текст"));
    expect(screen.getAllByPlaceholderText("Текст блока")).toHaveLength(1);
    expect(screen.getByText(/Поддерживается маркдаун/)).toBeInTheDocument();
    await userEvent.click(screen.getByText("+ Фото"));
    expect(screen.getByText("Прикрепить фото")).toBeInTheDocument();
    await userEvent.click(screen.getByText("+ Видео"));
    expect(screen.getByText("Выбрать видео")).toBeInTheDocument();
    await userEvent.click(screen.getByText("+ Галерея"));
    expect(screen.getByText("Выбрать фото")).toBeInTheDocument();
    // удаление: два блока → две кнопки; удаляем первый (текст)
    const removeButtons = screen.getAllByRole("button", {
      name: "Удалить блок",
    });
    await userEvent.click(elementAt(removeButtons, 0, "нет кнопки удаления"));
    expect(screen.queryByPlaceholderText("Текст блока")).toBeNull();
    expect(
      screen.getAllByRole("button", { name: "Удалить блок" }),
    ).toHaveLength(3);
  });

  it("перемещение блоков стрелками меняет порядок", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("+ Текст"));
    await userEvent.click(screen.getByText("+ Текст"));
    const before = screen.getAllByPlaceholderText("Текст блока");
    const firstBefore = before[0];
    const secondBefore = before[1];
    if (firstBefore === undefined || secondBefore === undefined) {
      throw new Error("не найдены textarea блоков");
    }
    await userEvent.type(firstBefore, "Первый");
    await userEvent.type(secondBefore, "Второй");
    // у первого блока «вверх» недоступна, жмём «вниз»
    const upButtons = screen.getAllByRole("button", {
      name: "Переместить вверх",
    });
    expect((upButtons[0] as HTMLButtonElement | undefined)?.disabled).toBe(
      true,
    );
    const downButtonsBefore = screen.getAllByRole("button", {
      name: "Переместить вниз",
    });
    await userEvent.click(elementAt(downButtonsBefore, 0, "нет кнопки вниз"));
    const after = screen.getAllByPlaceholderText("Текст блока");
    expect((after[0] as HTMLTextAreaElement | undefined)?.value).toBe(
      "Второй",
    );
    expect((after[1] as HTMLTextAreaElement | undefined)?.value).toBe(
      "Первый",
    );
    // у последнего блока «вниз» недоступна
    const downButtons = screen.getAllByRole("button", {
      name: "Переместить вниз",
    });
    expect((downButtons[1] as HTMLButtonElement | undefined)?.disabled).toBe(
      true,
    );
  });

  it("блок-пустышка блокирует публикацию, после заполнения — публикует", async () => {
    await fillBaseFields();
    await userEvent.click(screen.getByText("+ Текст"));
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(screen.getByText(/Блок «Текст» не заполнен/)).toBeInTheDocument();
    expect(createRecipeMock).not.toHaveBeenCalled();
    const textarea = screen.getByPlaceholderText("Текст блока");
    await userEvent.type(textarea, "Готово");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(createRecipeMock).toHaveBeenCalledTimes(1);
  });

  it("без блоков публикация блокируется", async () => {
    await fillBaseFields();
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(
      screen.getByText("Добавьте хотя бы один блок контента"),
    ).toBeInTheDocument();
    expect(createRecipeMock).not.toHaveBeenCalled();
  });

  it("фото-блок: загрузка с прогрессом и upload_key в payload", async () => {
    uploadAttachmentMock.mockResolvedValue({
      object_key: "recipes/1/photo.avif",
      public_url: "https://storage.example.com/recipes/1/photo.avif",
    });
    await fillBaseFields();
    await userEvent.click(screen.getByText("+ Фото"));
    const input = blockFileInput("Прикрепить фото");
    await userEvent.upload(
      input,
      new File(["x"], "photo.jpg", { type: "image/jpeg" }),
    );
    // превью появилось сразу, после загрузки — признак статуса done
    await screen.findByAltText("photo.jpg");
    await screen.findByText("photo.jpg");
    await waitUploadsDone();
    expect(uploadAttachmentMock).toHaveBeenCalledTimes(1);
    await addTextBlock("Жарить");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    const createCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    expect(createCall[0]["blocks"]).toEqual([
      { kind: "image", upload_key: "recipes/1/photo.avif" },
      { kind: "text", text: "Жарить" },
    ]);
  });

  it("видео-блок «Ссылка» даёт video_link в payload, не-https отклоняется", async () => {
    await fillBaseFields();
    await addTextBlock("Жарить");
    await userEvent.click(screen.getByText("+ Видео"));
    await userEvent.click(screen.getByRole("button", { name: "Ссылка" }));
    const linkInput = screen.getByPlaceholderText("https://ссылка на видео");
    await userEvent.type(linkInput, "http://example.com/video");
    expect(
      screen.getByText("Ссылка должна начинаться с https://"),
    ).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(createRecipeMock).not.toHaveBeenCalled();
    await userEvent.clear(linkInput);
    await userEvent.type(linkInput, "https://vimeo.com/76979871");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(createRecipeMock).toHaveBeenCalledTimes(1);
    const createCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    expect(createCall[0]["blocks"]).toEqual([
      { kind: "text", text: "Жарить" },
      { kind: "video_link", url: "https://vimeo.com/76979871" },
    ]);
  });

  it("галерея: мультизагрузка, удаление миниатюры, items в payload", async () => {
    uploadAttachmentMock.mockResolvedValue({
      object_key: "recipes/1/g.avif",
      public_url: "https://storage.example.com/recipes/1/g.avif",
    });
    await fillBaseFields();
    await addTextBlock("Жарить");
    await userEvent.click(screen.getByText("+ Галерея"));
    const input = blockFileInput("Выбрать фото");
    await userEvent.upload(input, [
      new File(["a"], "one.jpg", { type: "image/jpeg" }),
      new File(["b"], "two.jpg", { type: "image/jpeg" }),
    ]);
    await screen.findByAltText("one.jpg");
    await screen.findByAltText("two.jpg");
    await waitUploadsDone();

    // удаляем обе миниатюры — галерея-пустышка блокирует публикацию
    const removeThumbs = screen.getAllByTitle("Удалить фото");
    await userEvent.click(elementAt(removeThumbs, 0, "нет миниатюры one"));
    expect(screen.queryByAltText("one.jpg")).toBeNull();
    const removeLast = screen.getAllByTitle("Удалить фото");
    await userEvent.click(elementAt(removeLast, 0, "нет миниатюры two"));
    expect(screen.queryByAltText("two.jpg")).toBeNull();
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(screen.getByText(/Блок «Галерея» не заполнен/)).toBeInTheDocument();
    expect(createRecipeMock).not.toHaveBeenCalled();

    // добавляем ещё после создания блока
    const addInput = blockFileInput("Выбрать фото");
    await userEvent.upload(
      addInput,
      new File(["c"], "three.jpg", { type: "image/jpeg" }),
    );
    await screen.findByAltText("three.jpg");
    await waitUploadsDone();
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(createRecipeMock).toHaveBeenCalledTimes(1);
    const createCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    expect(createCall[0]["blocks"]).toEqual([
      { kind: "text", text: "Жарить" },
      {
        kind: "gallery",
        items: ["recipes/1/g.avif"],
      },
    ]);
  });

  it("предпросмотр показывает шапку и блоки тем же рендерером, публикация оттуда", async () => {
    uploadAttachmentMock.mockResolvedValue({
      object_key: "recipes/1/photo.avif",
      public_url: "https://storage.example.com/recipes/1/photo.avif",
    });
    await fillBaseFields();
    await addTextBlock("## Шаг 1\nЖарить");
    await userEvent.click(screen.getByText("+ Фото"));
    await userEvent.upload(
      blockFileInput("Прикрепить фото"),
      new File(["x"], "photo.jpg", { type: "image/jpeg" }),
    );
    await screen.findByText("photo.jpg");
    await waitUploadsDone();

    await userEvent.click(
      screen.getByRole("button", { name: "Предпросмотр" }),
    );
    const preview = screen.getByRole("dialog", {
      name: "Предпросмотр рецепта",
    });
    expect(
      within(preview).getByRole("heading", { name: "Предпросмотр" }),
    ).toBeInTheDocument();
    // шапка: название, теги, время, ингредиенты, обложка
    expect(within(preview).getByText("Блины")).toBeInTheDocument();
    expect(within(preview).getByText("Обед")).toBeInTheDocument();
    expect(within(preview).getByText("30 мин.")).toBeInTheDocument();
    expect(within(preview).getByText(/Мука/)).toBeInTheDocument();
    // блоки рендерит RecipeBlocks: маркдаун + фото
    expect(
      within(preview).getByRole("heading", { level: 2, name: "Шаг 1" }),
    ).toBeInTheDocument();
    expect(within(preview).getByAltText("Фото рецепта")).toBeInTheDocument();

    await userEvent.click(
      within(preview).getByRole("button", { name: "Опубликовать" }),
    );
    expect(createRecipeMock).toHaveBeenCalledTimes(1);
    expect(await screen.findByText("Страница рецепта")).toBeInTheDocument();
  });

  it("предпросмотр не открывается с блоком-пустышкой", async () => {
    await fillBaseFields();
    await userEvent.click(screen.getByText("+ Текст"));
    await userEvent.click(
      screen.getByRole("button", { name: "Предпросмотр" }),
    );
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByText(/не заполнен/)).toBeInTheDocument();
  });
});

describe("RecipeForm (mode=edit)", () => {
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
    ],
    blocks: [
      { id: 101, kind: "text", order: 0, text: "Варить час" },
      {
        id: 102,
        kind: "image",
        order: 1,
        url: "https://storage.example.com/recipes/1/photo.avif",
      },
      {
        id: 103,
        kind: "gallery",
        order: 2,
        items: [
          {
            id: 201,
            url: "https://storage.example.com/recipes/1/g1.avif",
            order: 0,
          },
          {
            id: 202,
            url: "https://storage.example.com/recipes/1/g2.avif",
            order: 1,
          },
        ],
      },
    ],
    is_favorited: false,
    is_in_shopping_cart: false,
  };

  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue(TAGS);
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

  it("префиллит поля и блоки из сохранённого рецепта", async () => {
    expect(await screen.findByDisplayValue("Борщ")).toBeInTheDocument();
    expect(await screen.findByDisplayValue("60")).toBeInTheDocument();
    expect(await screen.findByDisplayValue("Варить час")).toBeInTheDocument();
    expect(await screen.findByText("Мука")).toBeInTheDocument();
    // блоки: фото-превью и две миниатюры галереи
    expect(await screen.findByAltText("photo.avif")).toBeInTheDocument();
    expect(await screen.findByAltText("g1.avif")).toBeInTheDocument();
    expect(screen.getByAltText("g2.avif")).toBeInTheDocument();
    expect(getRecipeMock).toHaveBeenCalledWith(7);
  });

  it("сохранение вызывает updateRecipe с blocks из префилла", async () => {
    await screen.findByAltText("g2.avif");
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
    }[];
    expect(ingredients[0]).toEqual({ id: 5, amount: 300 });
    expect(payload["text"]).toBeUndefined();
    expect(payload["attachments"]).toBeUndefined();
    expect(payload["blocks"]).toEqual([
      { kind: "text", text: "Варить час" },
      { kind: "image", upload_key: "recipes/1/photo.avif" },
      {
        kind: "gallery",
        items: ["recipes/1/g1.avif", "recipes/1/g2.avif"],
      },
    ]);
    // файл не менялся — image не перезаливается
    expect(payload["file"]).toBeUndefined();
    expect(await screen.findByText("Страница рецепта")).toBeInTheDocument();
  });

  it("перемещение и удаление блоков работают в edit-режиме", async () => {
    await screen.findByAltText("g2.avif");
    // текст-блок (первая карточка) вниз — после фото
    const downButtons = screen.getAllByRole("button", {
      name: "Переместить вниз",
    });
    await userEvent.click(elementAt(downButtons, 0, "нет кнопки вниз"));
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    const updateCall = updateRecipeMock.mock.calls[0] as unknown as [
      number,
      Record<string, unknown>,
    ];
    const blocks = updateCall[1]["blocks"] as { kind: string }[];
    expect(blocks.map((block) => block.kind)).toEqual([
      "image",
      "text",
      "gallery",
    ]);
    expect(await screen.findByText("Страница рецепта")).toBeInTheDocument();
  });
});
