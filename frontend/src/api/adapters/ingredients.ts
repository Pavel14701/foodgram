import { request } from "../client";
import type { components } from "../generated/types";

type Schemas = components["schemas"];

export interface SearchIngredientsParams {
  page?: number;
  limit?: number;
  name?: string;
}

export async function searchIngredients(
  params: SearchIngredientsParams = {},
): Promise<Schemas["PaginatedIngredientOut"]> {
  const query = new URLSearchParams();
  if (params.page !== undefined) query.set("page", String(params.page));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  if (params.name !== undefined && params.name !== "")
    query.set("name", params.name);
  const queryString = query.toString();
  const path = queryString
    ? `/api/v1/ingredients/?${queryString}`
    : "/api/v1/ingredients/";
  return request<Schemas["PaginatedIngredientOut"]>(path);
}

export interface CreateIngredientInput {
  name: string;
  measurement_unit: string;
}

/**
 * POST /api/v1/ingredients/ (auth). Инлайн-создание кастомного ингредиента
 * из формы рецепта. Контракт: при 200 ингредиент уже существовал
 * (поиск без учёта регистра), при 201 создан; в обоих случаях тело: IngredientOut.
 */
export async function createIngredient(
  input: CreateIngredientInput,
): Promise<Schemas["IngredientOut"]> {
  const body: Schemas["IngredientCreateIn"] = {
    name: input.name,
    measurement_unit: input.measurement_unit,
  };
  return request<Schemas["IngredientOut"]>("/api/v1/ingredients/", {
    method: "POST",
    body,
  });
}
