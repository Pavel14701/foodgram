import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { render } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ForgotPassword } from "./index";

const resetPasswordMock = vi.fn();

// Страница импортирует barrel components, который тянет тяжёлый
// RecipeForm: тесту страницы он не нужен, стабим точку экспорта.
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError: стаб нужен в моке
  ApiError: class ApiError extends Error {},
  NotFoundError: class NotFoundError extends Error {},
  api: {
    auth: {
      resetPassword: (...args: unknown[]) => resetPasswordMock(...args),
    },
  },
}));

const ApiErrorStub = (await import("../../api")).ApiError as unknown as new (
  message: string,
) => Error;

async function submitEmail(email: string): Promise<void> {
  await userEvent.type(screen.getByPlaceholderText("Email"), email);
  await userEvent.click(screen.getByRole("button", { name: "Восстановить" }));
}

const SUCCESS_MESSAGE =
  "Если аккаунт с такой почтой существует, мы отправили письмо со ссылкой. Ссылка действует 60 минут.";

describe("ForgotPassword", () => {
  beforeEach(() => {
    resetPasswordMock.mockReset();
  });

  it("успех: письмо уходит, показывается текст про письмо со ссылкой", async () => {
    resetPasswordMock.mockResolvedValue(undefined);
    render(<ForgotPassword />);

    expect(
      screen.getByRole("heading", { name: "Восстановление пароля" }),
    ).toBeInTheDocument();
    await submitEmail("me@example.com");

    expect(resetPasswordMock).toHaveBeenCalledWith({
      email: "me@example.com",
    });
    expect(await screen.findByText(SUCCESS_MESSAGE)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Войти" })).toHaveAttribute(
      "href",
      "/signin",
    );
  });

  it("429: подсказка про час, форма остаётся", async () => {
    resetPasswordMock.mockRejectedValue(
      Object.assign(new ApiErrorStub("throttled"), { status: 429 }),
    );
    render(<ForgotPassword />);

    await submitEmail("me@example.com");

    expect(
      await screen.findByText("Слишком много попыток. Попробуйте через час."),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Восстановить" }),
    ).toBeInTheDocument();
    expect(screen.queryByText(SUCCESS_MESSAGE)).not.toBeInTheDocument();
  });

  it("400: сообщение бэкенда под формой", async () => {
    // type=email отсекает мусор ещё на клиенте, поэтому 400 ловим
    // корректным по формату адресом: текст бэкенда показываем как есть
    resetPasswordMock.mockRejectedValue(
      new Error("Enter a valid email address"),
    );
    render(<ForgotPassword />);

    await submitEmail("wrong@example.com");

    expect(
      await screen.findByText("Enter a valid email address"),
    ).toBeInTheDocument();
    expect(screen.queryByText(SUCCESS_MESSAGE)).not.toBeInTheDocument();
  });

  it("у поля почты есть доступное имя", () => {
    render(<ForgotPassword />);
    expect(screen.getByRole("textbox", { name: "Email" })).toBeInTheDocument();
  });
});
