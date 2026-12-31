import { screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../../api/generated/types";
import { AuthContext, UserContext } from "../../contexts";
import { queryClient } from "../../di/QueryProvider";
import { renderWithQuery } from "../../test/query-test";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

const unsubscribeMock = vi.fn();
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
    mailings: {
      unsubscribe: (...args: unknown[]) => unsubscribeMock(...args),
    },
  },
}));

const { Unsubscribe } = await import("./index");

type ProfilePatch = Partial<UserPrivateOut>;

function renderPage(
  auth: boolean,
  initialEntry: string,
  onProfileUpdate?: (patch: ProfilePatch) => void,
): void {
  renderWithQuery(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthContext.Provider value={auth}>
        <UserContext.Provider value={{ id: 7, email: "me@example.com" }}>
          <Routes>
            <Route
              path="/unsubscribe"
              element={
                <Unsubscribe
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

describe("Unsubscribe", () => {
  beforeEach(() => {
    unsubscribeMock.mockReset();
    getTokenMock.mockReset().mockReturnValue(null);
    queryClient.clear();
  });

  it("без токена: «Ссылка неполная», запрос не уходит", () => {
    renderPage(false, "/unsubscribe");
    expect(screen.getByText("Ссылка неполная")).toBeInTheDocument();
    expect(unsubscribeMock).not.toHaveBeenCalled();
    expect(screen.getByRole("link", { name: "К рецептам" })).toHaveAttribute(
      "href",
      "/recipes",
    );
  });

  it("пока запрос в полёте: «Отписываемся...»", () => {
    unsubscribeMock.mockReturnValue(new Promise(() => undefined));
    renderPage(false, "/unsubscribe?token=abc");
    expect(screen.getByText("Отписываемся...")).toBeInTheDocument();
  });

  it("успех у анонима: текст отписки и «Войти»", async () => {
    unsubscribeMock.mockResolvedValue(undefined);
    renderPage(false, "/unsubscribe?token=abc");
    expect(
      await screen.findByText("Вы отписались от рассылок Foodgram"),
    ).toBeInTheDocument();
    expect(unsubscribeMock).toHaveBeenCalledWith({ token: "abc" });
    expect(screen.getByRole("link", { name: "Войти" })).toHaveAttribute(
      "href",
      "/signin",
    );
  });

  it("успех у авторизованного: «Настроить в профиле», кэш и колбэк патчат mailouts", async () => {
    getTokenMock.mockReturnValue("token-value");
    queryClient.setQueryData(["user", "me"], {
      id: 7,
      email_confirmed: true,
      mailouts_enabled: true,
    });
    unsubscribeMock.mockResolvedValue(undefined);
    const profilePatches: ProfilePatch[] = [];
    renderPage(true, "/unsubscribe?token=abc", (patch) => {
      profilePatches.push(patch);
    });

    expect(
      await screen.findByText("Вы отписались от рассылок Foodgram"),
    ).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Настроить в профиле" });
    expect(link).toHaveAttribute("href", "/user/7");
    const me = queryClient.getQueryData<{ mailouts_enabled: boolean }>([
      "user",
      "me",
    ]);
    expect(me?.mailouts_enabled).toBe(false);
    expect(profilePatches).toEqual([{ mailouts_enabled: false }]);
  });
});
