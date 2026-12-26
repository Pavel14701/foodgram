import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Button } from "./index";

describe("Button", () => {
  it("рендерит <button> с базовым и модификаторным классами", () => {
    render(<Button modifier="style_dark">Сохранить</Button>);
    const button = screen.getByRole("button", { name: "Сохранить" });
    expect(button).toHaveClass("button");
    expect(button).toHaveClass("button_style_dark");
  });

  it("по умолчанию type=button, при type=submit — submit", () => {
    render(
      <>
        <Button>Обычная</Button>
        <Button type="submit">Сабмит</Button>
      </>,
    );
    expect(screen.getByRole("button", { name: "Обычная" })).toHaveAttribute(
      "type",
      "button",
    );
    expect(screen.getByRole("button", { name: "Сабмит" })).toHaveAttribute(
      "type",
      "submit",
    );
  });

  it("clickHandler вызывается по клику", async () => {
    const onClick = vi.fn();
    render(<Button clickHandler={onClick}>Клик</Button>);
    await userEvent.click(screen.getByRole("button", { name: "Клик" }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("href превращает кнопку в ссылку", () => {
    render(<Button href="/recipes">На главную</Button>);
    const link = screen.getByRole("link", { name: "На главную" });
    expect(link).toHaveAttribute("href", "/recipes");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("disabled блокирует кнопку и вешает класс", () => {
    render(
      <Button disabled clickHandler={() => undefined}>
        Недоступно
      </Button>,
    );
    const button = screen.getByRole("button", { name: "Недоступно" });
    expect(button).toBeDisabled();
    expect(button).toHaveClass("button_disabled");
  });

  it("data-атрибуты пробрасываются на <button>", () => {
    render(
      <Button data-tooltip-id="tip" data-tooltip-content="Подсказка">
        ?
      </Button>,
    );
    expect(screen.getByRole("button")).toHaveAttribute(
      "data-tooltip-id",
      "tip",
    );
  });
});
