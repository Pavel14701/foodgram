import { request } from "../client";
import type { components } from "../generated/types";

type Schemas = components["schemas"];

export async function listTags(): Promise<Schemas["TagOut"][]> {
  return request<Schemas["TagOut"][]>("/api/v1/tags/");
}

export interface CreateTagInput {
  name: string;
}

/**
 * POST /api/v1/tags/ (auth). Инлайн-создание пользовательского тега
 * из формы рецепта. Контракт: при 200 тег уже существовал (поиск без учёта
 * регистра), при 201 создан; slug генерирует бэкенд, в обоих случаях
 * тело: TagOut.
 */
export async function createTag(
  input: CreateTagInput,
): Promise<Schemas["TagOut"]> {
  const body: Schemas["TagCreateIn"] = { name: input.name };
  return request<Schemas["TagOut"]>("/api/v1/tags/", {
    method: "POST",
    body,
  });
}
