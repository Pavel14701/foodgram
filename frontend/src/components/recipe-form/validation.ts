import type { IngredientDraft } from "../../utils/ingredients";
import {
  blockIncompleteMessage,
  findFirstIncompleteBlock,
  isBlockFailed,
  isBlockUploading,
} from "../../utils/recipe-blocks";
import type { RecipeBlockDraft } from "../../utils/recipe-blocks";
import type { TagWithValue } from "./shared";

/** Подсказка валидации: текст и ключ места в форме, у которого она живёт. */
export interface ValidationHint {
  anchor: string;
  message: string;
}

/** Результат проверки перед публикацией. */
export interface FormValidation {
  message: string;
  /** Ключ места в форме: поле ("name", "tags", ...) или `block:{localId}`. */
  anchor: string;
}

/** Ключ якоря блока в карте рефов. */
export function blockAnchorKey(localId: string): string {
  return `block:${localId}`;
}

/** Значения полей формы, которых требует полная валидация. */
export interface FormValues {
  recipeName: string;
  tags: TagWithValue[];
  recipeIngredients: IngredientDraft[];
  recipeTime: string;
  recipeFile: File | string | null;
  blocks: RecipeBlockDraft[];
}

/**
 * Полная валидация перед публикацией: поля формы + блоки
 * ("пустышки": пустой текст, файл не выбран/не залит: блокировать).
 */
export function validateForm(values: FormValues): FormValidation | null {
  if (values.recipeName.trim() === "") {
    return { message: "Укажите название", anchor: "name" };
  }
  if (values.tags.filter((tag) => tag.value).length === 0) {
    return { message: "Выберите хотя бы один тег", anchor: "tags" };
  }
  if (values.recipeIngredients.length === 0) {
    return {
      message: "Добавьте минимум один ингредиент",
      anchor: "ingredients",
    };
  }
  if (values.recipeTime.trim() === "") {
    return { message: "Укажите время приготовления", anchor: "time" };
  }
  if (values.recipeFile === "" || values.recipeFile === null) {
    return { message: "Добавьте обложку", anchor: "cover" };
  }
  if (values.blocks.length === 0) {
    return { message: "Добавьте блок контента", anchor: "blocks" };
  }
  const uploading = values.blocks.find(isBlockUploading);
  if (uploading !== undefined) {
    return {
      message: "Дождитесь загрузки файлов в блоках",
      anchor: blockAnchorKey(uploading.localId),
    };
  }
  const failed = values.blocks.find(isBlockFailed);
  if (failed !== undefined) {
    return {
      message:
        "Удалите файл, который не удалось загрузить, или загрузите его заново",
      anchor: blockAnchorKey(failed.localId),
    };
  }
  const incomplete = findFirstIncompleteBlock(values.blocks);
  if (incomplete !== null) {
    const position = values.blocks.findIndex(
      (block) => block.localId === incomplete.localId,
    );
    return {
      message: blockIncompleteMessage(incomplete, position),
      anchor: blockAnchorKey(incomplete.localId),
    };
  }
  return null;
}
