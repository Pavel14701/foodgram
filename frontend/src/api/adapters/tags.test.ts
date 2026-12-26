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

const { listTags, createTag } = await import("./tags");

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

  it("createTag — POST /api/v1/tags/ с именем (slug генерирует бэкенд)", async () => {
    const created = { id: 3, name: "Постное", slug: "postnoe" };
    requestMock.mockResolvedValue(created);
    const tag = await createTag({ name: "Постное" });
    expect(tag).toEqual(created);
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; body: { name: string } },
    ];
    expect(path).toBe("/api/v1/tags/");
    expect(options.method).toBe("POST");
    expect(options.body).toEqual({ name: "Постное" });
  });
});
