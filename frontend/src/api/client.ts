import type { components } from "./generated/types";

type ErrorDetail = components["schemas"]["ErrorDetail"];
type ErrorModel = components["schemas"]["ErrorModel"];

const API_URL = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
const TOKEN_STORAGE_KEY = "token";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: readonly ErrorDetail[];

  constructor(status: number, payload: ErrorModel | null) {
    const firstMessage = payload?.detail[0]?.msg ?? `HTTP ${String(status)}`;
    super(firstMessage);
    this.name = "ApiError";
    this.status = status;
    this.detail = payload?.detail ?? [];
  }

  fieldErrors(): Record<string, string[]> {
    const grouped: Record<string, string[]> = {};
    for (const entry of this.detail) {
      const loc = entry.loc ?? [];
      const stringParts = loc.filter(
        (part): part is string => typeof part === "string",
      );
      const meaningful = stringParts.filter(
        (part) => part !== "body" && part !== "query" && part !== "path",
      );
      const key = meaningful.join(".") || "_global";
      const bucket = grouped[key] ?? [];
      bucket.push(entry.msg);
      grouped[key] = bucket;
    }
    return grouped;
  }
}

export class ValidationError extends ApiError {}
export class UnauthorizedError extends ApiError {}
export class ForbiddenError extends ApiError {}
export class NotFoundError extends ApiError {}
export class ResponseValidationError extends ApiError {}
export class ServerError extends ApiError {}

export const authToken = {
  get(): string | null {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  },
  set(token: string): void {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  },
  clear(): void {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  },
};

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  auth?: boolean;
  signal?: AbortSignal;
}

function classifyError(status: number, payload: ErrorModel | null): ApiError {
  if (status === 400) return new ValidationError(status, payload);
  if (status === 401) return new UnauthorizedError(status, payload);
  if (status === 403) return new ForbiddenError(status, payload);
  if (status === 404) return new NotFoundError(status, payload);
  if (status === 422) return new ResponseValidationError(status, payload);
  return new ServerError(status, payload);
}

async function readErrorPayload(
  response: Response,
): Promise<ErrorModel | null> {
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) return null;
  try {
    return (await response.json()) as ErrorModel;
  } catch {
    return null;
  }
}

function buildHeaders(
  auth: boolean,
  hasBody: boolean,
): Record<string, string> {
  const headers: Record<string, string> = {};
  if (hasBody) headers["Content-Type"] = "application/json";
  if (auth) {
    const token = authToken.get();
    if (token) headers["Authorization"] = `Token ${token}`;
  }
  return headers;
}

export async function request<TResponse>(
  path: string,
  options: RequestOptions = {},
): Promise<TResponse> {
  const { method = "GET", body, auth = true, signal } = options;
  const headers = buildHeaders(auth, body !== undefined);
  const url = path.startsWith("http") ? path : `${API_URL}${path}`;

  const init: RequestInit = { method, headers };
  if (body !== undefined) {
    init.body = JSON.stringify(body);
  }
  if (signal !== undefined) {
    init.signal = signal;
  }

  const response = await fetch(url, init);

  if (response.status === 204) {
    return undefined as TResponse;
  }

  if (response.ok) {
    const contentType = response.headers.get("content-type") ?? "";
    if (contentType.includes("application/json")) {
      return (await response.json()) as TResponse;
    }
    return (await response.text()) as TResponse;
  }

  const payload = await readErrorPayload(response);
  throw classifyError(response.status, payload);
}

export async function requestBlob(
  path: string,
  options: RequestOptions = {},
): Promise<{ blob: Blob; filename: string }> {
  const { method = "GET", auth = true, signal } = options;
  const headers = buildHeaders(auth, false);
  const url = path.startsWith("http") ? path : `${API_URL}${path}`;

  const init: RequestInit = { method, headers };
  if (signal !== undefined) {
    init.signal = signal;
  }

  const response = await fetch(url, init);

  if (!response.ok) {
    const payload = await readErrorPayload(response);
    throw classifyError(response.status, payload);
  }

  const disposition = response.headers.get("content-disposition") ?? "";
  const match = /filename="?([^"]+)"?/.exec(disposition);
  const filename = match?.[1] ?? "shopping-list.txt";

  return { blob: await response.blob(), filename };
}
