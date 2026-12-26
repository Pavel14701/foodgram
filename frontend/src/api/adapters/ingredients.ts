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
