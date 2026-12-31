import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../../api/generated/types";
import { AuthContext, UserContext } from "../../contexts";
import { queryClient } from "../../di/QueryProvider";
import { renderWithQuery } from "../../test/query-test";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

const confirmEmailMock = vi.fn();
const resendEmailConfirmMock = vi.fn();
const getTokenMock = vi.fn();

// Страница импортирует barrel components, который тянет тяжёлый
// RecipeForm: тесту страницы он не нужен, стабим точку экспорта.
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

vi.mock("../../api", () => ({
  // configs/errors делает instanceof ApiError: стаб нужен в моке
  ApiError: class ApiError extends Error {},
  NotFoundError: class NotFoundError extends Error {},
  authToken: {
    get: (...args: unknown[]) => getTokenMock(...args),
    set: vi.fn(),
    clear: vi.fn(),
  },
  api: {
    auth: {
      confirmEmail: (...args: unknown[]) => confirmEmailMock(...args),
      resendEmailConfirm: (...args: unknown[]) =>
        resendEmailConfirmMock(...args),
    },
  },
}));

const { EmailConfirm } = await import("./index");

type ProfilePatch = Partial<UserPrivateOut>;

function renderPage(
  auth: boolean,
  initialEntry: string,
  onProfileUpdate?: (patch: ProfilePatch) => void,
): void {
  renderWithQuery(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthContext.Provider value={auth}>
        <UserContext.Provider
          value={{
            id: 7,
            email: "me@example.com",
            email_confirmed: false,
          }}
        >
          <Routes>
            <Route
              path="/email-confirm"
              element={
                <EmailConfirm
                  {...(onProfileUpdate !== undefined
                    ? { onProfileUpdate }
                    : {})}
                />
              }
            />
            <Route path="/signin" element={<p>вход</p>} />
            <Route path="/recipes" element={<p>рецепты</p>} />
            <Route path="/user/7" element={<p>профиль</p>} />
          </Routes>
        </UserContext.Provider>
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

const ApiErrorStub = (await import("../../api")).ApiError as unknown as new (
  message: string,
) => Error;

describe("EmailConfirm", () => {
  beforeEach(() => {
    confirmEmailMock.mockReset();
    resendEmailConfirmMock.mockReset();
    getTokenMock.mockReset().mockReturnValue(null);
    queryClient.clear();
  });

  it("без токена: сразу ошибка, запрос не уходит, анону вход и подсказка", () => {
    renderPage(false, "/email-confirm");
    expect(
      screen.getByText("Ссылка недействительна или истекла"),
    ).toBeInTheDocument();
    expect(confirmEmailMock).not.toHaveBeenCalled();
    const link = screen.getByRole("link", { name: "Войти" });
    expect(link).toHaveAttribute("href", "/signin");
    expect(
      screen.getByText("Новое письмо можно запросить в профиле после входа."),
    ).toBeInTheDocument();
  });

  it("пока запрос в полёте: состояние загрузки", () => {
    confirmEmailMock.mockReturnValue(new Promise(() => undefined));
    renderPage(false, "/email-confirm?token=abc");
    expect(screen.getByText("Подтверждаем почту...")).toBeInTheDocument();
  });

  it("успех: статус и кнопка «К рецептам»; анону кэш не патчится", async () => {
    confirmEmailMock.mockResolvedValue(undefined);
    const profilePatches: ProfilePatch[] = [];
    renderPage(false, "/email-confirm?token=abc", (patch) => {
      profilePatches.push(patch);
    });
    expect(await screen.findByText("Почта подтверждена")).toBeInTheDocument();
    expect(confirmEmailMock).toHaveBeenCalledWith({ token: "abc" });
    expect(screen.getByRole("link", { name: "К рецептам" })).toHaveAttribute(
      "href",
      "/recipes",
    );
    expect(queryClient.getQueryData(["user", "me"])).toBeUndefined();
    expect(profilePatches).toEqual([]);
  });

  it("успех у авторизованного: кэш профиля и колбэк получили email_confirmed", async () => {
    getTokenMock.mockReturnValue("token-value");
    queryClient.setQueryData(["user", "me"], {
      id: 7,
      email_confirmed: false,
      mailouts_enabled: true,
    });
    confirmEmailMock.mockResolvedValue(undefined);
    const profilePatches: ProfilePatch[] = [];
    renderPage(true, "/email-confirm?token=abc", (patch) => {
      profilePatches.push(patch);
    });

    expect(await screen.findByText("Почта подтверждена")).toBeInTheDocument();
    const me = queryClient.getQueryData<{
      email_confirmed: boolean;
      mailouts_enabled: boolean;
    }>(["user", "me"]);
    expect(me?.email_confirmed).toBe(true);
    expect(me?.mailouts_enabled).toBe(true);
    expect(profilePatches).toEqual([{ email_confirmed: true }]);
  });

  it("ошибка у авторизованного: resend и «В профиль»; resend 204: письмо отправлено", async () => {
    confirmEmailMock.mockRejectedValue(new Error("invalid"));
    resendEmailConfirmMock.mockResolvedValue(undefined);
    renderPage(true, "/email-confirm?token=expired");

    expect(
      await screen.findByText("Ссылка недействительна или истекла"),
    ).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Отправить письмо ещё раз" }),
    );
    expect(resendEmailConfirmMock).toHaveBeenCalledWith({
      email: "me@example.com",
    });
    expect(await screen.findByText("Письмо отправлено")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "В профиль" });
    expect(link).toHaveAttribute("href", "/user/7");
  });

  it("resend 429: подсказка про час", async () => {
    confirmEmailMock.mockRejectedValue(new Error("invalid"));
    resendEmailConfirmMock.mockRejectedValue(
      Object.assign(new ApiErrorStub("throttled"), { status: 429 }),
    );
    renderPage(true, "/email-confirm?token=expired");

    await screen.findByText("Ссылка недействительна или истекла");
    await userEvent.click(
      screen.getByRole("button", { name: "Отправить письмо ещё раз" }),
    );
    expect(
      await screen.findByText("Письмо уже отправлено, попробуйте через час"),
    ).toBeInTheDocument();
  });

  it("ошибка у анонима: «Войти», resend-кнопки нет", async () => {
    confirmEmailMock.mockRejectedValue(new Error("invalid"));
    renderPage(false, "/email-confirm?token=expired");

    expect(
      await screen.findByText("Ссылка недействительна или истекла"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Отправить письмо ещё раз" }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Войти" })).toBeInTheDocument();
  });
});
