import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { AuthContext } from "../../contexts";
import type { SubmitErrorState } from "../../configs/errors";
import { SignIn } from "./index";

const EMPTY_ERROR: SubmitErrorState = { submitError: "" };

function renderSignIn(
  props: Partial<Parameters<typeof SignIn>[0]> = {},
): void {
  render(
    <MemoryRouter initialEntries={["/signin"]}>
      <Routes>
        <Route
          path="/signin"
          element={
            <SignIn
              onSignIn={props.onSignIn ?? (() => undefined)}
              submitError={props.submitError ?? EMPTY_ERROR}
              setSubmitError={props.setSubmitError ?? (() => undefined)}
            />
          }
        />
        <Route path="/recipes" element={<p>Рецепты</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("SignIn", () => {
  it("отправляет email и пароль в onSignIn", async () => {
    const onSignIn = vi.fn();
    renderSignIn({ onSignIn });
    await userEvent.type(
      screen.getByPlaceholderText("Email"),
      "me@example.com",
    );
    await userEvent.type(screen.getByPlaceholderText("Пароль"), "secret");
    await userEvent.click(screen.getByRole("button", { name: "Войти" }));
    expect(onSignIn).toHaveBeenCalledTimes(1);
    expect(onSignIn).toHaveBeenCalledWith({
      email: "me@example.com",
      password: "secret",
    });
  });

  it("показывает submitError от родителя", () => {
    renderSignIn({ submitError: { submitError: "Неверные данные" } });
    expect(screen.getByRole("alert")).toHaveTextContent("Неверные данные");
  });

  it("авторизованного пользователя переводит на /recipes", () => {
    render(
      <AuthContext.Provider value={true}>
        <MemoryRouter initialEntries={["/signin"]}>
          <Routes>
            <Route
              path="/signin"
              element={
                <SignIn
                  onSignIn={() => undefined}
                  submitError={EMPTY_ERROR}
                  setSubmitError={() => undefined}
                />
              }
            />
            <Route path="/recipes" element={<p>Рецепты</p>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>,
    );
    expect(screen.getByText("Рецепты")).toBeInTheDocument();
  });

  it("ведёт на восстановление пароля по ссылке «Забыли пароль?»", () => {
    renderSignIn();
    const link = screen.getByRole("link", { name: "Забыли пароль?" });
    expect(link).toHaveAttribute("href", "/forgot-password");
  });

  it("у полей входа есть доступные имена", () => {
    renderSignIn();
    expect(screen.getByRole("textbox", { name: "Email" })).toBeInTheDocument();
    expect(screen.getByLabelText("Пароль")).toBeInTheDocument();
  });
});
