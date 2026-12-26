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
