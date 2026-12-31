import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { AuthContext } from "../../contexts";
import { Card } from "./index";

/** Базовые пропсы карточки: обработчики-моки настраиваются в тестах. */
function renderCard(props: Partial<Parameters<typeof Card>[0]> = {}): void {
  render(
    <MemoryRouter>
      <AuthContext.Provider value={true}>
        <Card
          id={7}
          name="Борщ"
          cooking_time={45}
          handleLike={props.handleLike ?? (() => undefined)}
          handleAddToCart={props.handleAddToCart ?? (() => undefined)}
          updateOrders={() => undefined}
          {...props}
        />
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

/** Первый вызов handleAddToCart: { id, toAdd, callback }. */
function firstCartCall(handleAddToCart: ReturnType<typeof vi.fn>): {
  id: number | undefined;
  toAdd: boolean | undefined;
  hasCallback: boolean;
} {
  const call = handleAddToCart.mock.calls[0] as unknown as [
    { id: number; toAdd: boolean; callback: () => void },
  ];
  return {
    id: call[0].id,
    toAdd: call[0].toAdd,
    hasCallback: typeof call[0].callback === "function",
  };
}

describe("Card", () => {
  it("кнопка покупок: «Добавить в покупки» и клик добавляет", async () => {
    const handleAddToCart = vi.fn();
    renderCard({ handleAddToCart });
    await userEvent.click(
      screen.getByRole("button", { name: "Добавить в покупки" }),
    );
    const call = firstCartCall(handleAddToCart);
    expect(call.id).toBe(7);
    expect(call.toAdd).toBe(true);
    expect(call.hasCallback).toBe(true);
  });

  it("рецепт в списке покупок: кнопка-переключатель читается как «В списке покупок»", async () => {
    const handleAddToCart = vi.fn();
    renderCard({ handleAddToCart, is_in_shopping_cart: true });
    const button = screen.getByRole("button", { name: "В списке покупок" });
    // Прежнего текста «Рецепт добавлен» больше нет
    expect(screen.queryByText("Рецепт добавлен")).toBeNull();
    await userEvent.click(button);
    const call = firstCartCall(handleAddToCart);
    expect(call.id).toBe(7);
    expect(call.toAdd).toBe(false);
  });

  it("кнопка избранного: иконка с доступным именем по состоянию", async () => {
    const handleLike = vi.fn();
    const { rerender } = render(
      <MemoryRouter>
        <AuthContext.Provider value={true}>
          <Card
            id={7}
            name="Борщ"
            is_favorited={false}
            handleLike={handleLike}
            handleAddToCart={() => undefined}
            updateOrders={() => undefined}
          />
        </AuthContext.Provider>
      </MemoryRouter>,
    );
    expect(
      screen.getByRole("button", { name: "Добавить в избранное" }),
    ).toBeInTheDocument();
    rerender(
      <MemoryRouter>
        <AuthContext.Provider value={true}>
          <Card
            id={7}
            name="Борщ"
            is_favorited={true}
            handleLike={handleLike}
            handleAddToCart={() => undefined}
            updateOrders={() => undefined}
          />
        </AuthContext.Provider>
      </MemoryRouter>,
    );
    expect(
      screen.getByRole("button", { name: "Удалить из избранного" }),
    ).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Удалить из избранного" }),
    );
    expect(handleLike).toHaveBeenCalledWith({ id: 7, toLike: false });
  });
});
