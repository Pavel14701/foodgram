import { render, screen } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router";
import { describe, expect, it } from "vitest";
import { ProtectedRoute } from "./index";

function renderWithRouter(loggedIn: boolean | null): void {
  render(
    <MemoryRouter initialEntries={["/secret"]}>
      <Routes>
        <Route
          path="/secret"
          element={
            <ProtectedRoute loggedIn={loggedIn}>
              <p>Секретная страница</p>
            </ProtectedRoute>
          }
        />
        <Route path="/recipes" element={<p>Рецепты</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("ProtectedRoute", () => {
  it("авторизованный пользователь видит содержимое", () => {
    renderWithRouter(true);
    expect(screen.getByText("Секретная страница")).toBeInTheDocument();
  });

  it("гость перенаправляется на /recipes", () => {
    renderWithRouter(false);
    expect(screen.getByText("Рецепты")).toBeInTheDocument();
    expect(screen.queryByText("Секретная страница")).toBeNull();
  });

  it("неизвестный статус (null) тоже отправляет на /recipes", () => {
    renderWithRouter(null);
    expect(screen.getByText("Рецепты")).toBeInTheDocument();
  });
});
