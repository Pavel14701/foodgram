import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import type { SubmitErrorState } from "../../configs/errors";
import { SignUp } from "./index";

const EMPTY_ERROR: SubmitErrorState = { submitError: "" };

function renderSignUp(props: {
  successNotice?: string;
  submitError?: SubmitErrorState;
}): void {
  render(
    <MemoryRouter initialEntries={["/signup"]}>
      <SignUp
        onSignUp={() => undefined}
        submitError={props.submitError ?? EMPTY_ERROR}
        setSubmitError={() => undefined}
        {...(props.successNotice !== undefined
          ? { successNotice: props.successNotice }
          : {})}
      />
    </MemoryRouter>,
  );
}

describe("SignUp", () => {
  it("после успешной регистрации показывает адрес письма подтверждения", () => {
    renderSignUp({
      successNotice: "Мы отправили письмо для подтверждения на me@example.com",
    });
    expect(
      screen.getByText(
        "Мы отправили письмо для подтверждения на me@example.com",
      ),
    ).toHaveAttribute("role", "status");
  });

  it("без notice строки нет", () => {
    renderSignUp({});
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("ошибка регистрации отображается под формой", () => {
    renderSignUp({ submitError: { submitError: "Такой email уже есть" } });
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Такой email уже есть",
    );
  });

  it("у всех полей регистрации есть доступные имена", () => {
    renderSignUp({});
    expect(screen.getByRole("textbox", { name: "Имя" })).toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "Фамилия" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "Имя пользователя" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("textbox", { name: "Адрес электронной почты" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Пароль")).toBeInTheDocument();
  });
});
