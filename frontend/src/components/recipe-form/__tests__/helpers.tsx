import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router";
import { renderWithQuery } from "../../../test/query-test";
import { RecipeForm } from "../index";

export const TAGS = [
  { id: 1, name: "Обед", slug: "обед" },
  { id: 2, name: "Завтрак", slug: "завтрак" },
];

export function renderForm(props: Parameters<typeof RecipeForm>[0]): void {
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

export async function addIngredient(
  name: string,
  amount: string,
): Promise<void> {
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
export function elementAt(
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

/**
 * Выбор тега через поиск: печатаем запрос, кликаем вариант в дропдауне.
 */
export async function selectTag(name: string): Promise<void> {
  await userEvent.type(screen.getByLabelText("Поиск тега"), name);
  const dropdown = document.querySelector(".tagOptions");
  if (dropdown === null) {
    throw new Error(`не найден дропдаун тегов для «${name}»`);
  }
  await userEvent.click(within(dropdown as HTMLElement).getByText(name));
}

/** Снятие выбранного тега крестиком на чипе. */
export async function removeTag(name: string): Promise<void> {
  const chip = screen.getByText(name).closest("div");
  if (chip === null) {
    throw new Error(`не найден чип тега «${name}»`);
  }
  const remove = (chip as HTMLElement).querySelector('[title="Убрать тег"]');
  if (remove === null) {
    throw new Error(`не найден крестик чипа «${name}»`);
  }
  await userEvent.click(remove);
}

/**
 * Базовые поля (название, ингредиент, время, обложка) до блоков.
 * Теги по умолчанию невыбранные: выбираем оба через поиск.
 */
export async function fillBaseFields(): Promise<void> {
  await screen.findByText("Теги");
  await selectTag("Обед");
  await selectTag("Завтрак");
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

/** WYSIWYG-редакторы текст-блоков (contenteditable с aria-label). */
export function blockEditors(): HTMLElement[] {
  return screen.getAllByRole("textbox", { name: "Текст блока" });
}

/** Новый текст-блок с текстом. */
export async function addTextBlock(text: string): Promise<void> {
  await userEvent.click(screen.getByText("+ Текст"));
  const editors = blockEditors();
  const editor = editors.at(-1);
  if (editor === undefined) {
    throw new Error("не найден редактор блока");
  }
  await userEvent.type(editor, text);
}

/** input[type=file] внутри блока по тексту кнопки-лейбла. */
export function blockFileInput(buttonText: string): HTMLInputElement {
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
export async function waitUploadsDone(): Promise<void> {
  await waitFor(() => {
    expect(screen.queryByText(/загрузка \d+%/)).toBeNull();
    expect(screen.queryByText(/%\s*$/)).toBeNull();
  });
}
