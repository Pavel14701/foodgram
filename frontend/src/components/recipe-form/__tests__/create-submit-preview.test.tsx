import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../../api", async () => (await import("./api-mock")).apiModule);

import {
  createRecipeMock,
  listTagsMock,
  searchIngredientsMock,
  uploadAttachmentMock,
} from "./api-mock";
import {
  TAGS,
  addTextBlock,
  blockFileInput,
  fillBaseFields,
  renderForm,
  waitUploadsDone,
} from "./helpers";

describe("RecipeForm (mode=create): публикация и предпросмотр", () => {
  beforeEach(() => {
    listTagsMock.mockReset().mockResolvedValue(TAGS);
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
    uploadAttachmentMock.mockReset();
    createRecipeMock.mockReset().mockResolvedValue({ id: 42 });
    renderForm({ mode: "create" });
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

  it("пустой сабмит: подсказка «Укажите название» внутри обёртки поля названия", async () => {
    await screen.findByText("Теги");
    fireEvent.click(screen.getByRole("button", { name: "Опубликовать" }));
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Укажите название");
    // подсказка живёт внутри обёртки-якоря поля названия
    const nameInput = screen.getByLabelText("Название рецепта");
    const anchor =
      nameInput.closest("label")?.parentElement?.parentElement ?? null;
    expect(anchor).not.toBeNull();
    expect(anchor?.contains(alert)).toBe(true);
    expect(createRecipeMock).not.toHaveBeenCalled();
  });

  it("подсказка валидации не исчезает по таймеру, гаснет при изменении поля", async () => {
    await screen.findByText("Теги");
    vi.useFakeTimers();
    try {
      fireEvent.click(screen.getByRole("button", { name: "Опубликовать" }));
      expect(screen.getByRole("alert")).toHaveTextContent("Укажите название");
      // подсветка гаснет через 2 с, подсказка живёт дольше
      vi.advanceTimersByTime(3000);
      expect(screen.getByRole("alert")).toHaveTextContent("Укажите название");
    } finally {
      vi.useRealTimers();
    }
    // ввод названия очищает подсказку
    await userEvent.type(screen.getByLabelText("Название рецепта"), "Б");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("серверная ошибка публикации показывается у кнопки, не подсказкой валидации", async () => {
    createRecipeMock.mockRejectedValueOnce(new Error("Сервис недоступен"));
    await fillBaseFields();
    await addTextBlock("Жарить");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(await screen.findByText("Сервис недоступен")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("предпросмотр показывает рецепт вёрсткой страницы (single-card), публикация оттуда", async () => {
    uploadAttachmentMock.mockResolvedValue({
      object_key: "recipes/1/photo.avif",
      public_url: "https://storage.example.com/recipes/1/photo.avif",
    });
    await fillBaseFields();
    // в WYSIWYG печатается плоский текст: разметка только кнопками
    await addTextBlock("Шаг 1: Жарить лук");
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
    // Та же вёрстка, что на странице рецепта: H1 в элементе с классом
    // single-card__title, шапка в single-card__header
    const title = within(preview).getByRole("heading", {
      level: 1,
      name: "Блины",
    });
    expect(title.className).toContain("single-card__title");
    expect(
      preview.querySelector('[class*="single-card__header"]'),
    ).not.toBeNull();
    expect(title.closest('[class*="single-card__header"]')).not.toBeNull();
    // Теги, время, ингредиенты: как на странице: Ingredients с классами
    // ingredients__* (не собственные previewIngredients)
    expect(within(preview).getByText("Обед")).toBeInTheDocument();
    expect(within(preview).getByText("30 мин.")).toBeInTheDocument();
    const ingredientsList = preview.querySelector(
      '[class*="ingredients__list"]',
    );
    expect(ingredientsList).not.toBeNull();
    expect(ingredientsList?.textContent).toContain("Мука - 200 г");
    // Блоки внутри того же контейнера блоков, что на странице
    const blocksSection = preview.querySelector(
      '[class*="single-card__blocks"]',
    );
    expect(blocksSection).not.toBeNull();
    expect(blocksSection?.textContent).toContain("Шаг 1: Жарить лук");
    expect(within(preview).getByAltText("Фото рецепта")).toBeInTheDocument();
    // Кнопок-мутаций в превью нет (избранное/покупки/подписка/правка)
    expect(within(preview).queryByText("Добавить в покупки")).toBeNull();
    expect(within(preview).queryByText("Редактировать рецепт")).toBeNull();
    // Автор в превью: не ссылка
    expect(
      preview.querySelector('[class*="single-card__link"]')?.tagName,
    ).not.toBe("A");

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
    expect(screen.getByText("Блок 1: заполните текст")).toBeInTheDocument();
  });
});
