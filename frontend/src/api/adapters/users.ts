import { request } from "../client";
import type { components } from "../generated/types";
import { uploadImage } from "./uploads";

type Schemas = components["schemas"];

export async function getUser(
  userId: number,
): Promise<Schemas["UserPublicOut"]> {
  return request<Schemas["UserPublicOut"]>(`/api/v1/users/${String(userId)}/`);
}

export interface ListUsersParams {
  page?: number;
  limit?: number;
}

export async function listUsers(
  params: ListUsersParams = {},
): Promise<Schemas["PaginatedUserPublicOut"]> {
  const query = new URLSearchParams();
  if (params.page !== undefined) query.set("page", String(params.page));
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  const queryString = query.toString();
  const path = queryString
    ? `/api/v1/users/?${queryString}`
    : "/api/v1/users/";
  return request<Schemas["PaginatedUserPublicOut"]>(path);
}

export async function updateAvatar(
  file: File,
): Promise<Schemas["UserPrivateOut"]> {
  const presign = await uploadImage(file, "avatar");
  const body: Schemas["AvatarIn"] = {
    avatar_key: presign.object_key,
  };
  return request<Schemas["UserPrivateOut"]>("/api/v1/users/me/avatar/", {
    method: "PUT",
    body,
  });
}

export async function deleteAvatar(): Promise<void> {
  return request<undefined>("/api/v1/users/me/avatar/", {
    method: "DELETE",
  });
}

export async function updateMe(
  body: Schemas["UserUpdateIn"],
): Promise<Schemas["UserPrivateOut"]> {
  return request<Schemas["UserPrivateOut"]>("/api/v1/users/me/", {
    method: "PATCH",
    body,
  });
}
