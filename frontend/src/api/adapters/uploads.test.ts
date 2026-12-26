import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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

const { uploadImage } = await import("./uploads");

describe("uploads adapter", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    requestMock.mockReset();
    setTokenMock.mockReset();
    clearTokenMock.mockReset();
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("недопустимый тип файла — ошибка без обращения к API", async () => {
    const file = new File([], "x.txt", { type: "text/plain" });
    await expect(uploadImage(file, "recipe_image")).rejects.toThrow(
      /Недопустимый тип файла/,
    );
    expect(requestMock).not.toHaveBeenCalled();
  });

  it("presign POST → PUT на upload_url с тем же Content-Type, без Authorization", async () => {
    requestMock.mockResolvedValue({
      object_key: "recipes/1/uuid.png",
      upload_url: "http://localhost:3900/foodgram/recipes/1/uuid.png",
    });
    fetchMock.mockResolvedValue({ ok: true });
    const file = new File([], "a.png", { type: "image/png" });
    await uploadImage(file, "recipe_image");
    const [presignPath, presignOptions] = requestMock.mock.calls[0] as [
      string,
      { method: string; body: { purpose: string; content_type: string } },
    ];
    expect(presignPath).toBe("/api/v1/uploads/presign/");
    expect(presignOptions.method).toBe("POST");
    expect(presignOptions.body.purpose).toBe("recipe_image");
    expect(presignOptions.body.content_type).toBe("image/png");
    const [url, putInit] = fetchMock.mock.calls[0] as [
      string,
      { method: string; headers: Record<string, string>; body: File },
    ];
    expect(url).toBe("http://localhost:3900/foodgram/recipes/1/uuid.png");
    expect(putInit.method).toBe("PUT");
    expect(putInit.headers["Content-Type"]).toBe("image/png");
    expect("Authorization" in putInit.headers).toBe(false);
  });

  it("неудачный PUT в хранилище — ошибка с HTTP-статусом", async () => {
    requestMock.mockResolvedValue({
      object_key: "k",
      upload_url: "http://localhost:3900/k",
    });
    fetchMock.mockResolvedValue({ ok: false, status: 403 });
    const file = new File([], "a.png", { type: "image/png" });
    await expect(uploadImage(file, "recipe_image")).rejects.toThrow(
      /HTTP 403/,
    );
  });
});
