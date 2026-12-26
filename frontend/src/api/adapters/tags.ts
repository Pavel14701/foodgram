import { request } from "../client";
import type { components } from "../generated/types";

type Schemas = components["schemas"];

export async function listTags(): Promise<Schemas["TagOut"][]> {
  return request<Schemas["TagOut"][]>("/api/v1/tags/");
}
