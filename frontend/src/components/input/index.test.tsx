import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Input } from "./index";

describe("Input", () => {
  it("рендерит плейсхолдер и контролируемое значение", () => {
    render(
      <Input name="email" placeholder="Email" onChange={() => undefined} />,
    );
    const input = screen.getByPlaceholderText("Email");
    expect(input).toHaveAttribute("name", "email");
    expect(input).toHaveValue("");
  });

  it("onChange вызывается с вводом пользователя", async () => {
    const onChange = vi.fn();
    render(<Input name="email" placeholder="Email" onChange={onChange} />);
    await userEvent.type(screen.getByPlaceholderText("Email"), "a");
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("required вешает валидацию HTML5", () => {
    render(
      <Input
        name="email"
        required
        placeholder="Email"
        onChange={() => undefined}
      />,
    );
    expect(screen.getByPlaceholderText("Email")).toBeRequired();
  });

  it("submitError показывает текст ошибки", () => {
    render(
      <Input
        name="password"
        type="password"
        placeholder="Пароль"
        submitError={{ submitError: "Неверный пароль" }}
        onChange={() => undefined}
      />,
    );
    expect(screen.getByText("Неверный пароль")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("label выводится как подписка поля", () => {
    render(
      <Input
        name="name"
        label="Название рецепта"
        onChange={() => undefined}
      />,
    );
    expect(screen.getByText("Название рецепта")).toBeInTheDocument();
  });
});
