import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../../api", async () => (await import("./api-mock")).apiModule);

import {
  createRecipeMock,
  createTagMock,
  listTagsMock,
  searchIngredientsMock,
} from "./api-mock";
import {
  TAGS,
  addTextBlock,
  fillBaseFields,
  removeTag,
  renderForm,
  selectTag,
} from "./helpers";

describe("RecipeForm (mode=create): теги", () => {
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
    createRecipeMock.mockReset().mockResolvedValue({ id: 42 });
    renderForm({ mode: "create" });
  });

  it("снятый крестиком тег не попадает в payload", async () => {
    await screen.findByText("Теги");
    await fillBaseFields();
    await removeTag("Завтрак");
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
    await userEvent.type(screen.getByLabelText("Поиск тега"), "Постное");
    // совпадений нет: дропдаун предлагает создать новый
    await screen.findByText("Добавить «Постное»");
    await userEvent.click(screen.getByText("Добавить «Постное»"));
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

  it("дубликат выбранного тега: подсветка чипа, API не дёргается", async () => {
    await screen.findByText("Теги");
    await selectTag("Обед");
    await userEvent.type(screen.getByLabelText("Поиск тега"), "обед");
    // точное совпадение с уже выбранным: дропдаун без вариантов
    expect(document.querySelector(".tagOptions")).toBeNull();
    await userEvent.click(screen.getByText("Добавить"));
    expect(createTagMock).not.toHaveBeenCalled();
    // чип "Обед" один и подсвечен как дубликат
    const chips = screen.getAllByText("Обед");
    expect(chips).toHaveLength(1);
    const chip = chips[0]?.closest("div");
    expect(chip?.className).toContain("tagChipDuplicate");
  });

  it("лимит 10 тегов: счётчик, блокировка ввода и сообщения", async () => {
    await screen.findByText("Теги");
    let nextTagId = 100;
    createTagMock.mockImplementation((input: { name: string }) => {
      nextTagId += 1;
      return Promise.resolve({
        id: nextTagId,
        name: input.name,
        slug: input.name.toLowerCase(),
      });
    });
    for (let position = 1; position <= 10; position += 1) {
      const name = `Тег ${String(position)}`;
      await userEvent.type(screen.getByLabelText("Поиск тега"), name);
      await userEvent.click(screen.getByText(`Добавить «${name}»`));
      await screen.findByText(name);
    }
    expect(screen.getByText("10/10")).toBeInTheDocument();
    expect(screen.getByText("Максимум 10 тегов")).toBeInTheDocument();
    const searchInput = screen.getByLabelText("Поиск тега");
    expect((searchInput as HTMLInputElement).disabled).toBe(true);
    expect(screen.getByText("Добавить").className).toContain(
      "tagAddButtonDisabled",
    );
  });
});
