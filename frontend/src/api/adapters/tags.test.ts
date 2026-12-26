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

const { listTags } = await import("./tags");

describe("tags adapter", () => {
  beforeEach(() => {
    requestMock.mockReset();
    setTokenMock.mockReset();
    clearTokenMock.mockReset();
  });

  it("listTags — GET /api/v1/tags/ без параметров", async () => {
    requestMock.mockResolvedValue([]);
    await listTags();
    expect(requestMock).toHaveBeenCalledWith("/api/v1/tags/");
  });
});
