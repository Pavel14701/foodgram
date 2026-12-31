import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithQuery } from "../../test/query-test";

const resetPasswordConfirmMock = vi.fn();
const getTokenMock = vi.fn();
const revokeSessionMock = vi.fn();

// Страница импортирует barrel components, который тянет тяжёлый
// RecipeForm: тесту страницы он не нужен, стабим точку экспорта.
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

vi.mock("../../api", () => ({
  // стаб с fieldErrors: страница различает ошибку токена и ошибки пароля
  ApiError: class ApiError extends Error {
    fieldErrors(): Record<string, string[]> {
      return {};
    }
  },
  NotFoundError: class NotFoundError extends Error {},
  authToken: {
    get: (...args: unknown[]) => getTokenMock(...args),
    set: vi.fn(),
    clear: vi.fn(),
  },
  api: {
    auth: {
      resetPasswordConfirm: (...args: unknown[]) =>
        resetPasswordConfirmMock(...args),
    },
  },
}));

const { ResetPasswordConfirm } = await import("./index");

interface ApiErrorStub {
  fieldErrors: () => Record<string, string[]>;
}

async function apiErrorWithFields(
  fields: Record<string, string[]>,
): Promise<Error & ApiErrorStub> {
  const stub = (await import("../../api")).ApiError as unknown as new (
    message: string,
  ) => Error & ApiErrorStub;
  const error = new stub("api error");
  error.fieldErrors = () => fields;
  return error;
}

function renderPage(
  onSessionRevoked?: () => void,
  initialEntry?: string,
): void {
  renderWithQuery(
    <MemoryRouter
      initialEntries={[initialEntry ?? "/reset-password/confirm?token=abc"]}
    >
      <Routes>
        <Route
          path="/reset-password/confirm"
          element={
            <ResetPasswordConfirm
              {...(onSessionRevoked !== undefined ? { onSessionRevoked } : {})}
            />
          }
        />
        <Route path="/forgot-password" element={<p>восстановление</p>} />
        <Route path="/signin" element={<p>вход</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("ResetPasswordConfirm", () => {
  beforeEach(() => {
    resetPasswordConfirmMock.mockReset();
    getTokenMock.mockReset().mockReturnValue(null);
    revokeSessionMock.mockReset();
  });

  it("без токена: состояние ошибки и «Запросить новую», запрос не уходит", () => {
    renderPage(undefined, "/reset-password/confirm");
    expect(
      screen.getByText("Ссылка недействительна или истекла"),
    ).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Запросить новую" });
    expect(link).toHaveAttribute("href", "/forgot-password");
    expect(resetPasswordConfirmMock).not.toHaveBeenCalled();
  });

  it("короткий пароль: подсказка под формой, запрос не уходит", async () => {
    renderPage();
    await userEvent.type(screen.getByPlaceholderText("Новый пароль"), "12345");
    await userEvent.type(
      screen.getByPlaceholderText("Повторите пароль"),
      "12345",
    );
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    expect(
      screen.getByText("Пароль должен содержать минимум 8 символов"),
    ).toBeInTheDocument();
    expect(resetPasswordConfirmMock).not.toHaveBeenCalled();
  });

  it("несовпадающие пароли: подсказка, запрос не уходит", async () => {
    renderPage();
    await userEvent.type(
      screen.getByPlaceholderText("Новый пароль"),
      "parol_5678",
    );
    await userEvent.type(
      screen.getByPlaceholderText("Повторите пароль"),
      "parol_9999",
    );
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));
    expect(screen.getByText("Пароли не совпадают")).toBeInTheDocument();
    expect(resetPasswordConfirmMock).not.toHaveBeenCalled();
  });

  it("успех: «Пароль изменён» и «Войти»; с токеном в браузере сессия отозвана", async () => {
    getTokenMock.mockReturnValue("token-value");
    resetPasswordConfirmMock.mockResolvedValue(undefined);
    renderPage(revokeSessionMock);

    await userEvent.type(
      screen.getByPlaceholderText("Новый пароль"),
      "parol_5678",
    );
    await userEvent.type(
      screen.getByPlaceholderText("Повторите пароль"),
      "parol_5678",
    );
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));

    expect(resetPasswordConfirmMock).toHaveBeenCalledWith({
      token: "abc",
      new_password: "parol_5678",
    });
    expect(await screen.findByText("Пароль изменён")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Войти" })).toHaveAttribute(
      "href",
      "/signin",
    );
    expect(revokeSessionMock).toHaveBeenCalledTimes(1);
  });

  it("успех у анонима (токена в браузере нет): выход не выполняется", async () => {
    resetPasswordConfirmMock.mockResolvedValue(undefined);
    renderPage(revokeSessionMock);

    await userEvent.type(
      screen.getByPlaceholderText("Новый пароль"),
      "parol_5678",
    );
    await userEvent.type(
      screen.getByPlaceholderText("Повторите пароль"),
      "parol_5678",
    );
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));

    expect(await screen.findByText("Пароль изменён")).toBeInTheDocument();
    expect(revokeSessionMock).not.toHaveBeenCalled();
  });

  it("400 с loc=[token]: состояние ошибки ссылки", async () => {
    resetPasswordConfirmMock.mockRejectedValue(
      await apiErrorWithFields({ token: ["invalid or expired email link"] }),
    );
    renderPage();

    await userEvent.type(
      screen.getByPlaceholderText("Новый пароль"),
      "parol_5678",
    );
    await userEvent.type(
      screen.getByPlaceholderText("Повторите пароль"),
      "parol_5678",
    );
    await userEvent.click(screen.getByRole("button", { name: "Сохранить" }));

    expect(
      await screen.findByText("Ссылка недействительна или истекла"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Сохранить" }),
    ).not.toBeInTheDocument();
  });

  it("у полей нового пароля есть доступные имена", () => {
    renderPage();
    expect(screen.getByLabelText("Новый пароль")).toBeInTheDocument();
    expect(screen.getByLabelText("Повторите пароль")).toBeInTheDocument();
  });
});
