import { request } from "../client";
import type { components } from "../generated/types";

type Schemas = components["schemas"];

export async function unsubscribe(
  body: Schemas["UnsubscribeIn"],
): Promise<void> {
  return request<undefined>("/api/v1/mailings/unsubscribe/", {
    method: "POST",
    body,
    auth: false,
  });
}
