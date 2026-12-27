import { beforeEach, describe, expect, it, vi } from "vitest";

const requestMock = vi.fn();

vi.mock("../client", () => ({
  authToken: {
    get: vi.fn(),
    set: vi.fn(),
    clear: vi.fn(),
  },
  request: (...args: unknown[]) => requestMock(...args),
}));

const { unsubscribe } = await import("./mailings");

describe("mailings adapter", () => {
  beforeEach(() => {
    requestMock.mockReset();
  });

  it("unsubscribe: публичный POST /api/v1/mailings/unsubscribe/", async () => {
    requestMock.mockResolvedValue(undefined);
    await unsubscribe({ token: "1ZyXwVuT" });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string; body: { token: string }; auth: boolean },
    ];
    expect(path).toBe("/api/v1/mailings/unsubscribe/");
    expect(options.method).toBe("POST");
    expect(options.body.token).toBe("1ZyXwVuT");
    // Токен отписки самодостаточен: авторизация не требуется
    expect(options.auth).toBe(false);
  });
});
