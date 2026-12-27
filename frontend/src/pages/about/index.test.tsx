import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { About } from "./index";

function renderAbout(): void {
  render(
    <MemoryRouter initialEntries={["/about"]}>
      <About />
    </MemoryRouter>,
  );
}

describe("About", () => {
  it("у страницы ровно один h1 с названием сервиса", () => {
    renderAbout();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(
      screen.getByRole("heading", { level: 1, name: "Foodgram" }),
    ).toBeInTheDocument();
  });

  it("ровно шесть карточек с заголовками второго уровня", () => {
    renderAbout();
    const titles = [
      "Рецепты",
      "Предпросмотр и правка",
      "Каталог",
      "Избранное и список покупок",
      "Подписки",
      "Аккаунт и почта",
    ];
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(6);
    for (const title of titles) {
      expect(
        screen.getByRole("heading", { level: 2, name: title }),
      ).toBeInTheDocument();
    }
  });

  it("кнопка «Открыть каталог» ведёт в /recipes и оформлена primary-кнопкой", () => {
    renderAbout();
    const link = screen.getByRole("link", { name: "Открыть каталог" });
    expect(link).toHaveAttribute("href", "/recipes");
    expect(link).toHaveClass("button");
    expect(link).toHaveClass("button_style_dark");
  });

  it("дублирующих ссылок входа и регистрации на странице нет", () => {
    renderAbout();
    expect(screen.queryByRole("link", { name: "Войти" })).toBeNull();
    expect(
      screen.queryByRole("link", { name: "Зарегистрироваться" }),
    ).toBeNull();
  });
});
