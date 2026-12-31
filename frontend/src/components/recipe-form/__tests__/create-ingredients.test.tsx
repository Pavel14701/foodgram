import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../../api", async () => (await import("./api-mock")).apiModule);

import {
  createIngredientMock,
  createRecipeMock,
  listTagsMock,
  searchIngredientsMock,
} from "./api-mock";
import {
  TAGS,
  addIngredient,
  addTextBlock,
  renderForm,
  selectTag,
} from "./helpers";

describe("RecipeForm (mode=create): ингредиенты", () => {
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
    createIngredientMock.mockReset();
    createRecipeMock.mockReset().mockResolvedValue({ id: 42 });
    renderForm({ mode: "create" });
  });

  it("пустой ингредиент отклоняется с инлайн-ошибкой", async () => {
    await screen.findByText("Теги");
    await userEvent.click(screen.getByText("Добавить ингредиент"));
    expect(screen.getByText("Ингредиент не выбран")).toBeInTheDocument();
    expect(createRecipeMock).not.toHaveBeenCalled();
  });

  it("добавленная строка ингредиента с тем же разделителем, что в правке", async () => {
    await screen.findByText("Теги");
    await addIngredient("Мука", "200");
    const row = screen.getByText("Мука").parentElement;
    expect(row?.textContent).toContain("Мука - 200");
    expect(row?.textContent).not.toContain("Мука ,");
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

  it("объединение двух ингредиентов в вариацию: общая group в payload", async () => {
    await screen.findByText("Теги");
    await selectTag("Обед");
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
});
