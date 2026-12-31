import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { SubmitErrorState } from "../../configs/errors";

// Страница импортирует barrel components, который тянет тяжёлый
// RecipeForm: тесту страницы он не нужен, стабим точку экспорта.
vi.mock("../../components/recipe-form", () => ({
  RecipeForm: () => null,
}));

const { ChangePassword } = await import("./index");

const EMPTY_ERROR: SubmitErrorState = { submitError: "" };

function renderChangePassword(
  props: Partial<Parameters<typeof ChangePassword>[0]> = {},
): void {
  render(
    <ChangePassword
      onPasswordChange={props.onPasswordChange ?? (() => undefined)}
      submitError={props.submitError ?? EMPTY_ERROR}
      setSubmitError={props.setSubmitError ?? (() => undefined)}
    />,
  );
}

describe("ChangePassword", () => {
  it("отправляет старый и новый пароль в onPasswordChange", async () => {
    const onPasswordChange = vi.fn();
    renderChangePassword({ onPasswordChange });
    await userEvent.type(screen.getByLabelText("Старый пароль"), "old-pass");
    await userEvent.type(screen.getByLabelText("Новый пароль"), "new-pass-1");
    await userEvent.type(
      screen.getByLabelText("Подтвердите новый пароль"),
      "new-pass-1",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Изменить пароль" }),
    );
    expect(onPasswordChange).toHaveBeenCalledTimes(1);
    expect(onPasswordChange).toHaveBeenCalledWith({
      current_password: "old-pass",
      new_password: "new-pass-1",
    });
  });

  it("у всех полей смены пароля есть доступные имена", () => {
    renderChangePassword();
    expect(screen.getByLabelText("Старый пароль")).toBeInTheDocument();
    expect(screen.getByLabelText("Новый пароль")).toBeInTheDocument();
    expect(
      screen.getByLabelText("Подтвердите новый пароль"),
    ).toBeInTheDocument();
  });

  it("несовпадающие пароли: кнопка отправки заблокирована", async () => {
    renderChangePassword();
    await userEvent.type(screen.getByLabelText("Новый пароль"), "new-pass-1");
    await userEvent.type(
      screen.getByLabelText("Подтвердите новый пароль"),
      "other-pass",
    );
    expect(
      screen.getByRole("button", { name: "Изменить пароль" }),
    ).toBeDisabled();
  });
});
