import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";
import { NotFound } from "./index";

function renderNotFound(): void {
  render(
    <MemoryRouter initialEntries={["/unknown-page"]}>
      <Routes>
        <Route path="*" element={<NotFound />} />
        <Route path="/recipes" element={<p>Рецепты</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("NotFound", () => {
  it("показывает сообщение о пропаже страницы", () => {
    renderNotFound();
    expect(screen.getByText("Страница не найдена")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "логотип." })).toBeInTheDocument();
  });

  it("кнопка возвращает на /recipes", async () => {
    renderNotFound();
    await userEvent.click(screen.getByRole("button", { name: "На главную" }));
    expect(screen.getByText("Рецепты")).toBeInTheDocument();
    expect(screen.queryByText("Страница не найдена")).toBeNull();
  });
});
