import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { RecipeDetailOut } from "../../../api";
import { MemoryRouter, Route, Routes } from "react-router";
import { renderWithQuery } from "../../../test/query-test";
import { RecipeForm } from "../index";

vi.mock("../../../api", async () => (await import("./api-mock")).apiModule);

import {
  deleteRecipeMock,
  getRecipeMock,
  listTagsMock,
  updateRecipeMock,
} from "./api-mock";
import { TAGS, elementAt } from "./helpers";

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
    deleteRecipeMock.mockReset().mockResolvedValue(undefined);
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
    // текст-блок: WYSIWYG: содержимое предзаполнено в contenteditable
    const editor = await screen.findByRole("textbox", {
      name: "Текст блока",
    });
    expect(editor.textContent).toContain("Варить час");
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
    // файл не менялся: image не перезаливается
    expect(payload["file"]).toBeUndefined();
    expect(await screen.findByText("Страница рецепта")).toBeInTheDocument();
  });

  it("перемещение и удаление блоков работают в edit-режиме", async () => {
    await screen.findByAltText("g2.avif");
    // текст-блок (первая карточка) вниз: после фото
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

  it("текущая обложка показана превью по сохранённой ссылке, файл не перезагружают", async () => {
    await screen.findByDisplayValue("Борщ");
    // Превью обложки: существующая ссылка на изображение в фоне плитки
    const preview = await screen.findByText("Загрузить фото");
    const container = preview.closest("div");
    if (container === null) {
      throw new Error("не найден контейнер поля обложки");
    }
    const tile = container.querySelector('div[style*="background-image"]');
    if (tile === null) {
      throw new Error("не найдена плитка превью обложки");
    }
    expect(tile.getAttribute("style")).toContain(
      "https://example.com/old.jpg",
    );
    // Файл не выбран: сохранение уходит без перезаливки обложки
    const coverInput = document.querySelector<HTMLInputElement>(
      'input[type="file"]',
    );
    expect(coverInput?.value).toBe("");
  });

  it("поле количества в форме одно, без скрытого дубля", async () => {
    await screen.findByDisplayValue("Борщ");
    // Строка "в количестве" одна: скрытый мобильный дубль удалён
    expect(screen.getAllByText(/в количестве/)).toHaveLength(1);
    expect(
      screen.getByRole("spinbutton", { name: "Количество ингредиента" }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("spinbutton")).toHaveLength(1);
    // Разделитель строки ингредиента одинаков во всех режимах
    const row = screen.getByText("Мука").parentElement;
    expect(row?.textContent).toContain("Мука - 300");
  });

  it("«Удалить» - кнопка с ролью button, мутация стартует после подтверждения", async () => {
    await screen.findByDisplayValue("Борщ");
    const deleteButton = screen.getByRole("button", { name: "Удалить" });
    await userEvent.click(deleteButton);
    // Диалог подтверждения открыт, мутация ещё не стартовала
    expect(
      screen.getByText("Вы уверены, что хотите удалить рецепт?"),
    ).toBeInTheDocument();
    expect(deleteRecipeMock).not.toHaveBeenCalled();
    // "Нет": диалог закрывается, рецепт остаётся
    await userEvent.click(screen.getByRole("button", { name: "Нет" }));
    expect(
      screen.queryByText("Вы уверены, что хотите удалить рецепт?"),
    ).toBeNull();
    expect(deleteRecipeMock).not.toHaveBeenCalled();
    // "Да": мутация удаления стартует один раз
    await userEvent.click(deleteButton);
    await userEvent.click(screen.getByRole("button", { name: "Да" }));
    expect(deleteRecipeMock).toHaveBeenCalledTimes(1);
    expect(deleteRecipeMock).toHaveBeenCalledWith(7);
  });
});
