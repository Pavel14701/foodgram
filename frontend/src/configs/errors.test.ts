import { ApiError } from "../api";
import { describe, expect, it } from "vitest";
import { getErrorMessage, getRecipeErrorMessage } from "./errors";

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

  it("неизвестный источник — общий текст", () => {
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
