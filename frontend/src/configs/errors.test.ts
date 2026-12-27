import { ApiError } from "../api";
import { describe, expect, it } from "vitest";
import {
  getAuthErrorMessage,
  getErrorMessage,
  getRecipeErrorMessage,
  isRateLimited,
} from "./errors";

describe("getErrorMessage", () => {
  it("склеивает ошибки полей из ApiError", () => {
    const error = new ApiError(400, {
      detail: [
        {
          loc: ["body", "email"],
          msg: "Некорректный email",
          type: "validation_error",
        },
        {
          loc: ["body", "password"],
          msg: "Слишком короткий",
          type: "validation_error",
        },
      ],
    });
    expect(getErrorMessage(error)).toBe(
      "Некорректный email, Слишком короткий",
    );
  });

  it("возвращает message у обычной ошибки", () => {
    expect(getErrorMessage(new Error("Сеть недоступна"))).toBe(
      "Сеть недоступна",
    );
  });

  it("неизвестный источник: общий текст", () => {
    expect(getErrorMessage("строка")).toBe("Ошибка запроса");
  });
});

describe("getRecipeErrorMessage", () => {
  it("префиксует ошибки ингредиентов и времени готовки", () => {
    const error = new ApiError(400, {
      detail: [
        {
          loc: ["body", "ingredients", "0", "amount"],
          msg: "Обязательное поле",
          type: "validation_error",
        },
        {
          loc: ["body", "cooking_time"],
          msg: "Должно быть положительным",
          type: "validation_error",
        },
      ],
    });
    const message = getRecipeErrorMessage(error);
    expect(message).toContain("Ингредиенты:");
    expect(message).toContain("Время готовки:");
  });
});

describe("getAuthErrorMessage", () => {
  it("401 «user is not active»: приглашение подтвердить почту", () => {
    const error = new ApiError(401, {
      detail: [{ loc: [], msg: "user is not active", type: "auth_error" }],
    });
    expect(getAuthErrorMessage(error)).toBe(
      "Подтвердите почту по ссылке из письма",
    );
  });

  it("прочий 401: сообщение бэкенда без мапинга", () => {
    const error = new ApiError(401, {
      detail: [{ loc: [], msg: "invalid credentials", type: "auth_error" }],
    });
    expect(getAuthErrorMessage(error)).toBe("invalid credentials");
  });

  it("400: ошибки полей как у getErrorMessage", () => {
    const error = new ApiError(400, {
      detail: [
        {
          loc: ["body", "email"],
          msg: "Некорректный email",
          type: "validation_error",
        },
      ],
    });
    expect(getAuthErrorMessage(error)).toBe("Некорректный email");
  });
});

describe("isRateLimited", () => {
  it("429: лимит превышен", () => {
    expect(isRateLimited(new ApiError(429, null))).toBe(true);
  });

  it("400: не лимит", () => {
    expect(isRateLimited(new ApiError(400, null))).toBe(false);
  });

  it("обычная ошибка: не лимит", () => {
    expect(isRateLimited(new Error("offline"))).toBe(false);
  });
});
