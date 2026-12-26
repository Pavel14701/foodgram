import { beforeEach, describe, expect, it, vi } from "vitest";

const requestMock = vi.fn();
const setTokenMock = vi.fn();
const clearTokenMock = vi.fn();

vi.mock("../client", () => ({
  authToken: {
    get: vi.fn(),
    set: (...args: unknown[]) => setTokenMock(...args),
    clear: () => clearTokenMock(),
  },
  request: (...args: unknown[]) => requestMock(...args),
}));

const { searchIngredients } = await import("./ingredients");

describe("ingredients adapter", () => {
  beforeEach(() => {
    requestMock.mockReset();
    setTokenMock.mockReset();
    clearTokenMock.mockReset();
  });

  it("без параметров — путь без query", async () => {
    requestMock.mockResolvedValue({ count: 0 });
    await searchIngredients();
    expect(requestMock).toHaveBeenCalledWith("/api/v1/ingredients/");
  });

  it("page/limit/name собираются в query в порядке объявления", async () => {
    requestMock.mockResolvedValue({ count: 0 });
    await searchIngredients({ page: 2, limit: 10, name: "Молоко" });
    const [path] = requestMock.mock.calls[0] as [string];
    expect(path).toBe(
      "/api/v1/ingredients/?page=2&limit=10&name=%D0%9C%D0%BE%D0%BB%D0%BE%D0%BA%D0%BE",
    );
  });

  it("пустое name не попадает в query", async () => {
    requestMock.mockResolvedValue({ count: 0 });
    await searchIngredients({ name: "" });
    expect(requestMock).toHaveBeenCalledWith("/api/v1/ingredients/");
  });
});
