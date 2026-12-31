import {
  ATTACHMENT_IMAGE_CONTENT_TYPES,
  ATTACHMENT_VIDEO_CONTENT_TYPES,
} from "../../api";
import type { components } from "../../api/generated/types";

type TagOut = components["schemas"]["TagOut"];

/** Ингредиент из результатов поиска (схема API). */
export type IngredientOut = components["schemas"]["IngredientOut"];

/** Режим формы: создание нового рецепта или правка существующего. */
export type RecipeFormMode = "create" | "edit";

/** Тег из справочника с флажком "выбран в рецепте". */
export interface TagWithValue extends TagOut {
  value: boolean;
}

/** Черновик строки "ингредиент в количестве": поле поиска и выбор. */
export interface IngredientValue {
  name: string;
  id: number | null;
  amount: string;
  measurement_unit: string;
}

export const emptyIngredientValue: IngredientValue = {
  name: "",
  id: null,
  amount: "",
  measurement_unit: "",
};

export const FORM_TITLES: Record<RecipeFormMode, string> = {
  create: "Создание рецепта",
  edit: "Редактирование рецепта",
};

/** Продуктовый лимит: максимум тегов на одном рецепте. */
export const MAX_RECIPE_TAGS = 10;

/** Допустимые типы файлов для фото/галереи и видео (по контракту presign). */
export const IMAGE_ACCEPT: readonly string[] = ATTACHMENT_IMAGE_CONTENT_TYPES;
export const VIDEO_ACCEPT: readonly string[] = ATTACHMENT_VIDEO_CONTENT_TYPES;
