import { request } from "../client";
import type { components } from "../generated/types";

type Schemas = components["schemas"];

export interface ListSubscriptionsParams {
  page?: number;
  limit?: number;
  recipes_limit?: number;
}

export async function listSubscriptions(
  params: ListSubscriptionsParams = {},
): Promise<Schemas["PaginatedUserWithRecipesPublicOut"]> {
  const query = new URLSearchParams();
  if (params.page !== undefined) query.set("page", String(params.page));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  if (params.recipes_limit !== undefined)
    query.set("recipes_limit", String(params.recipes_limit));
  const queryString = query.toString();
  const path = queryString
    ? `/api/v1/users/subscriptions/?${queryString}`
    : "/api/v1/users/subscriptions/";
  return request<Schemas["PaginatedUserWithRecipesPublicOut"]>(path);
}

export interface SubscribeParams {
  recipes_limit?: number;
}

export async function subscribe(
  userId: number,
  params: SubscribeParams = {},
): Promise<Schemas["UserWithRecipesPublicOut"]> {
  const query = new URLSearchParams();
  if (params.recipes_limit !== undefined)
    query.set("recipes_limit", String(params.recipes_limit));
  const queryString = query.toString();
  const path = queryString
    ? `/api/v1/users/${String(userId)}/subscribe/?${queryString}`
    : `/api/v1/users/${String(userId)}/subscribe/`;
  return request<Schemas["UserWithRecipesPublicOut"]>(path, {
    method: "POST",
  });
}

export async function unsubscribe(userId: number): Promise<void> {
  return request<undefined>(`/api/v1/users/${String(userId)}/subscribe/`, {
    method: "DELETE",
  });
}
