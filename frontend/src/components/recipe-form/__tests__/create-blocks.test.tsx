import { screen, within } from "@testing-library/react";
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
  blockEditors,
  blockFileInput,
  elementAt,
  fillBaseFields,
  renderForm,
  waitUploadsDone,
} from "./helpers";

describe("RecipeForm (mode=create): блоки контента", () => {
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

  it("блоки добавляются и удаляются (без карточного хрома)", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("+ Текст"));
    expect(blockEditors()).toHaveLength(1);
    // TipTap реально смонтирован: contenteditable-поверхность ProseMirror
    const editable = document.querySelector('[contenteditable="true"]');
    expect(editable).not.toBeNull();
    expect(editable?.className).toContain("ProseMirror");
    // постоянного тулбара нет: форматирование в булбле по выделению
    expect(screen.queryByRole("toolbar")).toBeNull();
    // плейсхолдеры: первый текст-блок и последующие
    expect(
      document.querySelector('[data-placeholder="Расскажите рецепт..."]'),
    ).not.toBeNull();
    // контролы блока (↑ ↓ ✕): панель над телом блока, всегда в DOM
    expect(
      screen.getAllByRole("button", { name: "Переместить вверх" }),
    ).toHaveLength(1);
    await userEvent.click(screen.getByText("+ Текст"));
    // второй текст-блок: "Ещё раздел..."
    const placeholders = Array.from(
      document.querySelectorAll("[data-placeholder]"),
    ).map((element) => element.getAttribute("data-placeholder"));
    expect(placeholders).toContain("Расскажите рецепт...");
    expect(placeholders).toContain("Ещё раздел...");
    await userEvent.click(screen.getByText("+ Фото"));
    expect(screen.getByText("Прикрепить фото")).toBeInTheDocument();
    await userEvent.click(screen.getByText("+ Видео"));
    expect(screen.getByText("Выбрать видео")).toBeInTheDocument();
    await userEvent.click(screen.getByText("+ Галерея"));
    expect(screen.getByText("Выбрать фото")).toBeInTheDocument();
    // удаление: пять блоков; удаляем первый (текст)
    const removeButtons = screen.getAllByRole("button", {
      name: "Удалить блок",
    });
    await userEvent.click(elementAt(removeButtons, 0, "нет кнопки удаления"));
    // остался второй текст-блок, медиа-блоки на месте
    expect(blockEditors()).toHaveLength(1);
    expect(
      screen.getAllByRole("button", { name: "Удалить блок" }),
    ).toHaveLength(4);
  });

  it("перемещение блоков стрелками меняет порядок", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("+ Текст"));
    await userEvent.click(screen.getByText("+ Текст"));
    const before = blockEditors();
    const firstBefore = before[0];
    const secondBefore = before[1];
    if (firstBefore === undefined || secondBefore === undefined) {
      throw new Error("не найдены редакторы блоков");
    }
    await userEvent.type(firstBefore, "Первый");
    await userEvent.type(secondBefore, "Второй");
    // у первого блока "вверх" недоступна, жмём "вниз"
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
    const after = blockEditors();
    expect(after[0]?.textContent).toBe("Второй");
    expect(after[1]?.textContent).toBe("Первый");
    // у последнего блока "вниз" недоступна
    const downButtons = screen.getAllByRole("button", {
      name: "Переместить вниз",
    });
    expect((downButtons[1] as HTMLButtonElement | undefined)?.disabled).toBe(
      true,
    );
  });

  it("блок-пустышка блокирует публикацию, после заполнения: публикует", async () => {
    await fillBaseFields();
    await userEvent.click(screen.getByText("+ Текст"));
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(screen.getByText("Блок 1: заполните текст")).toBeInTheDocument();
    expect(createRecipeMock).not.toHaveBeenCalled();
    const editor = screen.getByRole("textbox", { name: "Текст блока" });
    await userEvent.type(editor, "Готово");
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
    expect(screen.getByText("Добавьте блок контента")).toBeInTheDocument();
    expect(createRecipeMock).not.toHaveBeenCalled();
  });

  it("панель контролов у текст-блока и gallery-блока одинаковая (aria-label)", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("+ Текст"));
    await userEvent.click(screen.getByText("+ Галерея"));
    // у каждого блока: по одной кнопке каждого действия (2 блока -> 2 кнопки)
    for (const name of [
      "Переместить вверх",
      "Переместить вниз",
      "Удалить блок",
    ]) {
      expect(screen.getAllByRole("button", { name })).toHaveLength(2);
    }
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
    // превью появилось сразу, после загрузки: признак статуса done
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

  it("фото-блок: переключатель разметки пишет layout в payload и превью", async () => {
    uploadAttachmentMock.mockResolvedValue({
      object_key: "recipes/1/photo.avif",
      public_url: "https://storage.example.com/recipes/1/photo.avif",
    });
    await fillBaseFields();
    await userEvent.click(screen.getByText("+ Фото"));
    await userEvent.upload(
      blockFileInput("Прикрепить фото"),
      new File(["x"], "photo.jpg", { type: "image/jpeg" }),
    );
    await screen.findByText("photo.jpg");
    await waitUploadsDone();
    // после загрузки доступен переключатель разметки; активна "Обычная"
    const group = screen.getByRole("group", { name: "Разметка фото" });
    expect(
      within(group).getByRole("button", { pressed: true }),
    ).toHaveTextContent("Обычная");
    // WYSIWYG: "Широкая": мини-баннер (cover-кроп), остальные: натуральные
    expect(screen.getByAltText("photo.jpg").className).not.toContain(
      "blockPreviewImageWide",
    );
    await userEvent.click(within(group).getByText("Широкая"));
    expect(screen.getByAltText("photo.jpg").className).toContain(
      "blockPreviewImageWide",
    );
    await userEvent.click(within(group).getByText("Слева"));
    expect(screen.getByAltText("photo.jpg").className).not.toContain(
      "blockPreviewImageWide",
    );
    expect(
      within(group).getByRole("button", { pressed: true }),
    ).toHaveTextContent("Слева");
    await addTextBlock("Жарить");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    const createCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    expect(createCall[0]["blocks"]).toEqual([
      {
        kind: "image",
        upload_key: "recipes/1/photo.avif",
        layout: "float_left",
      },
      { kind: "text", text: "Жарить" },
    ]);
  });

  it("видео-блок «Ссылка» даёт video_link в payload, не-https отклоняется", async () => {
    await fillBaseFields();
    await addTextBlock("Жарить");
    await userEvent.click(screen.getByText("+ Видео"));
    await userEvent.click(
      screen.getByRole("button", { name: "Видео: ссылка" }),
    );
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

    // удаляем обе миниатюры: галерея-пустышка блокирует публикацию
    const removeThumbs = screen.getAllByTitle("Удалить фото");
    await userEvent.click(elementAt(removeThumbs, 0, "нет миниатюры one"));
    expect(screen.queryByAltText("one.jpg")).toBeNull();
    const removeLast = screen.getAllByTitle("Удалить фото");
    await userEvent.click(elementAt(removeLast, 0, "нет миниатюры two"));
    expect(screen.queryByAltText("two.jpg")).toBeNull();
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    expect(
      screen.getByText("Блок 2: добавьте фото в галерею"),
    ).toBeInTheDocument();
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

  it("галерея: переключатель вариантов меняет черновик и уходит в payload", async () => {
    uploadAttachmentMock.mockResolvedValue({
      object_key: "recipes/1/g.avif",
      public_url: "https://storage.example.com/recipes/1/g.avif",
    });
    await fillBaseFields();
    await addTextBlock("Жарить");
    await userEvent.click(screen.getByText("+ Галерея"));
    await userEvent.upload(
      blockFileInput("Выбрать фото"),
      new File(["a"], "one.jpg", { type: "image/jpeg" }),
    );
    await screen.findByAltText("one.jpg");
    await waitUploadsDone();
    // переключатель как у фото: segmented-control с pill-кнопками
    const group = screen.getByRole("group", { name: "Разметка галереи" });
    expect(
      within(group).getByRole("button", { pressed: true }),
    ).toHaveTextContent("Ряд");
    await userEvent.click(within(group).getByText("Лента"));
    expect(
      within(group).getByRole("button", { pressed: true }),
    ).toHaveTextContent("Лента");
    await userEvent.click(within(group).getByText("Коллаж"));
    expect(
      within(group).getByRole("button", { pressed: true }),
    ).toHaveTextContent("Коллаж");
    await userEvent.click(
      screen.getByRole("button", { name: "Опубликовать" }),
    );
    const createCall = createRecipeMock.mock.calls[0] as unknown as [
      Record<string, unknown>,
    ];
    expect(createCall[0]["blocks"]).toEqual([
      { kind: "text", text: "Жарить" },
      {
        kind: "gallery",
        items: ["recipes/1/g.avif"],
        layout: "collage",
      },
    ]);
  });

  it("неудачная загрузка фото в галерею: видимый текст ошибки", async () => {
    uploadAttachmentMock.mockRejectedValue(
      new Error(
        "Не удалось загрузить файл в хранилище: файл больше лимита хранилища (HTTP 413)",
      ),
    );
    await fillBaseFields();
    await userEvent.click(screen.getByText("+ Галерея"));
    const input = blockFileInput("Выбрать фото");
    await userEvent.upload(
      input,
      new File(["a"], "one.jpg", { type: "image/jpeg" }),
    );
    const errorLine = await screen.findByText(
      /Не удалось загрузить файл в хранилище/,
    );
    // текст ошибки: видимый элемент, а не только title бейджа "ошибка"
    expect(errorLine).toBeVisible();
    expect(errorLine.textContent).toContain("one.jpg:");
    // бейдж на тайле с пометкой, какое фото упало, тоже остаётся
    expect(screen.getByText("ошибка")).toBeInTheDocument();
  });
});
