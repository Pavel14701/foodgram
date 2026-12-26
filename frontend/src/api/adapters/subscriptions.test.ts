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

const { listSubscriptions, subscribe, unsubscribe } =
  await import("./subscriptions");

describe("subscriptions adapter", () => {
  beforeEach(() => {
    requestMock.mockReset();
    setTokenMock.mockReset();
    clearTokenMock.mockReset();
  });

  it("listSubscriptions — GET /api/v1/users/subscriptions/", async () => {
    requestMock.mockResolvedValue({ count: 0 });
    await listSubscriptions();
    expect(requestMock).toHaveBeenCalledWith("/api/v1/users/subscriptions/");
  });

  it("subscribe — POST с recipes_limit в query", async () => {
    requestMock.mockResolvedValue({});
    await subscribe(7, { recipes_limit: 3 });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string },
    ];
    expect(path).toBe("/api/v1/users/7/subscribe/?recipes_limit=3");
    expect(options.method).toBe("POST");
  });

  it("unsubscribe — DELETE /api/v1/users/{id}/subscribe/", async () => {
    requestMock.mockResolvedValue(undefined);
    await unsubscribe(7);
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { method: string },
    ];
    expect(path).toBe("/api/v1/users/7/subscribe/");
    expect(options.method).toBe("DELETE");
  });
});
