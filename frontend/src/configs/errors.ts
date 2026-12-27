import { ApiError } from "../api";

export interface SubmitErrorState {
  submitError: string;
}

export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const messages = Object.values(error.fieldErrors()).flat();
    if (messages.length > 0) {
      return messages.join(", ");
    }
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Ошибка запроса";
}

/**
 * Сообщение об ошибке входа. Пока почта не подтверждена (режим обязательной
 * активации) вход возвращает 401 "user is not active": человеку нужен
 * понятный шаг, а не техническая формулировка бэкенда.
 */
export function getAuthErrorMessage(error: unknown): string {
  if (
    error instanceof ApiError &&
    error.status === 401 &&
    error.message.includes("user is not active")
  ) {
    return "Подтвердите почту по ссылке из письма";
  }
  return getErrorMessage(error);
}

/** Превышен лимит запросов (429): у страниц свои тексты для этого случая. */
export function isRateLimited(error: unknown): boolean {
  return error instanceof ApiError && error.status === 429;
}

export function getRecipeErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const entries = Object.entries(error.fieldErrors());
    if (entries.length > 0) {
      return entries
        .map(([field, messages]) => {
          if (field.startsWith("ingredients")) {
            return `Ингредиенты: ${messages.join(", ")}`;
          }
          if (field === "cooking_time") {
            return `Время готовки: ${messages.join(", ")}`;
          }
          return messages.join(", ");
        })
        .join(". ");
    }
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Ошибка запроса";
}
