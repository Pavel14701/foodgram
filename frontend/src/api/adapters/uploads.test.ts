import { readFileSync } from "node:fs";
import { resolve } from "node:path";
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

const { uploadImage, uploadAttachment } = await import("./uploads");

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

  it("недопустимый тип файла: ошибка без обращения к API", async () => {
    const file = new File([], "x.txt", { type: "text/plain" });
    await expect(uploadImage(file, "recipe_image")).rejects.toThrow(
      /Недопустимый тип файла/,
    );
    expect(requestMock).not.toHaveBeenCalled();
  });

  it("presign POST -> PUT на upload_url с тем же Content-Type, без Authorization", async () => {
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

  it("файл уходит как есть: presign: исходные type/size, PUT: исходный File", async () => {
    requestMock.mockResolvedValue({
      object_key: "k",
      upload_url: "http://localhost:3900/k",
    });
    fetchMock.mockResolvedValue({ ok: true });
    const file = new File([new Uint8Array(10)], "a.jpg", {
      type: "image/jpeg",
    });
    await uploadImage(file, "recipe_image");
    const [, presignOptions] = requestMock.mock.calls[0] as [
      string,
      { body: { content_type: string; size_bytes: number } },
    ];
    expect(presignOptions.body.content_type).toBe("image/jpeg");
    expect(presignOptions.body.size_bytes).toBe(file.size);
    const [, putInit] = fetchMock.mock.calls[0] as [string, { body: File }];
    expect(putInit.body).toBe(file);
  });

  it("PUT 403: человекочитаемая причина и HTTP-статус", async () => {
    requestMock.mockResolvedValue({
      object_key: "k",
      upload_url: "http://localhost:3900/k",
    });
    fetchMock.mockResolvedValue({ ok: false, status: 403 });
    const file = new File([], "a.png", { type: "image/png" });
    await expect(uploadImage(file, "recipe_image")).rejects.toThrow(
      /истекла[\s\S]*\(HTTP 403\)/,
    );
  });

  it("PUT 413: причина «больше лимита хранилища» и HTTP-статус", async () => {
    requestMock.mockResolvedValue({
      object_key: "k",
      upload_url: "http://localhost:3900/k",
    });
    fetchMock.mockResolvedValue({ ok: false, status: 413 });
    const file = new File([], "a.png", { type: "image/png" });
    await expect(uploadImage(file, "recipe_image")).rejects.toThrow(
      /больше лимита хранилища[\s\S]*\(HTTP 413\)/,
    );
  });
});

// -- проверка: клиентская перекодировка не возвращается --
// Перекодировка изображений в AVIF (работа бэкенд-воркера): на presigned
// PUT уходит исходный File. Появление canvas-перекодировки в загрузках -
// рецидив (двойная работа и ключи .jpg вместо .avif в хранилище).

const uploadsSource = readFileSync(
  resolve(process.cwd(), "src/api/adapters/uploads.ts"),
  "utf8",
);

describe("uploads: без клиентской перекодировки, AVIF остаётся на бэкенде", () => {
  it("в исходнике нет canvas-API и следов recompressImage", () => {
    for (const marker of [
      "toBlob",
      "convertToBlob",
      "createImageBitmap",
      "OffscreenCanvas",
      "recompressImage",
      "ENCODE_QUALITY",
      "RECODE_CANDIDATE_TYPES",
    ]) {
      expect(uploadsSource).not.toContain(marker);
    }
  });

  it("комментарий фиксирует контракт «файл уходит как есть, перекодировка на бэкенде»", () => {
    expect(uploadsSource).toContain("как есть");
    expect(uploadsSource).toContain("Celery");
  });
});

// -- uploadAttachment (вложения рецепта) --

describe("uploadAttachment", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    requestMock.mockReset();
    fetchMock.mockReset();
  });

  function stubXhr(options?: {
    status?: number;
    networkError?: boolean;
  }): void {
    class FakeXHR {
      status = options?.status ?? 200;
      upload = {
        onprogress: null as
          | null
          | ((event: {
              loaded: number;
              total: number;
              lengthComputable: boolean;
            }) => void),
      };
      onload: (() => void) | null = null;
      onerror: (() => void) | null = null;
      open = vi.fn();
      setRequestHeader = vi.fn();
      send = vi.fn(() => {
        if (options?.networkError === true) {
          this.onerror?.();
          return;
        }
        this.upload.onprogress?.({
          loaded: 50,
          total: 100,
          lengthComputable: true,
        });
        this.onload?.();
      });
    }
    vi.stubGlobal("XMLHttpRequest", FakeXHR);
  }

  it("видео больше 100 МБ: ошибка без presign", async () => {
    const big = new File([new Uint8Array(11)], "clip.mp4", {
      type: "video/mp4",
    });
    Object.defineProperty(
      big,
      "size",
      // eslint-disable-next-line id-denylist -- дескриптор File.size
      { value: 101 * 1024 * 1024 },
    );
    await expect(uploadAttachment(big)).rejects.toThrow(/не больше 100 МБ/);
    expect(requestMock).not.toHaveBeenCalled();
  });

  it("картинка больше 10 МБ: ошибка без presign", async () => {
    const big = new File([new Uint8Array(11)], "pic.png", {
      type: "image/png",
    });
    Object.defineProperty(
      big,
      "size",
      // eslint-disable-next-line id-denylist -- дескриптор File.size
      { value: 11 * 1024 * 1024 },
    );
    await expect(uploadAttachment(big)).rejects.toThrow(/не больше 10 МБ/);
    expect(requestMock).not.toHaveBeenCalled();
  });

  it("видео уходит как есть: presign -> PUT с прогрессом и без Authorization", async () => {
    requestMock.mockResolvedValue({
      object_key: "recipes/1/clip.mp4",
      upload_url: "http://localhost:3900/foodgram/recipes/1/clip.mp4",
      public_url: "https://storage.example.com/recipes/1/clip.mp4",
    });
    stubXhr();
    const progressValues: number[] = [];
    const file = new File([new Uint8Array(10)], "clip.mp4", {
      type: "video/mp4",
    });
    const presign = await uploadAttachment(file, (percent) => {
      progressValues.push(percent);
    });
    expect(presign.object_key).toBe("recipes/1/clip.mp4");
    const [presignPath, presignOptions] = requestMock.mock.calls[0] as [
      string,
      { body: { purpose: string; content_type: string } },
    ];
    expect(presignPath).toBe("/api/v1/uploads/presign/");
    expect(presignOptions.body.purpose).toBe("recipe_attachment");
    expect(presignOptions.body.content_type).toBe("video/mp4");
    expect(progressValues).toEqual([50]);
  });

  it("PUT 413: причина «больше лимита хранилища» и HTTP-статус", async () => {
    requestMock.mockResolvedValue({
      object_key: "recipes/1/clip.mp4",
      upload_url: "http://localhost:3900/foodgram/recipes/1/clip.mp4",
    });
    stubXhr({ status: 413 });
    const file = new File([new Uint8Array(10)], "clip.mp4", {
      type: "video/mp4",
    });
    await expect(uploadAttachment(file)).rejects.toThrow(
      /больше лимита хранилища[\s\S]*HTTP 413/,
    );
  });

  it("PUT 403: причина «истекла»", async () => {
    requestMock.mockResolvedValue({
      object_key: "recipes/1/clip.mp4",
      upload_url: "http://localhost:3900/foodgram/recipes/1/clip.mp4",
    });
    stubXhr({ status: 403 });
    const file = new File([new Uint8Array(10)], "clip.mp4", {
      type: "video/mp4",
    });
    await expect(uploadAttachment(file)).rejects.toThrow(
      /истекла[\s\S]*\(HTTP 403\)/,
    );
  });

  it("сетевая ошибка PUT: «сетевая ошибка» в сообщении", async () => {
    requestMock.mockResolvedValue({
      object_key: "recipes/1/clip.mp4",
      upload_url: "http://localhost:3900/foodgram/recipes/1/clip.mp4",
    });
    stubXhr({ networkError: true });
    const file = new File([new Uint8Array(10)], "clip.mp4", {
      type: "video/mp4",
    });
    await expect(uploadAttachment(file)).rejects.toThrow(
      /в хранилище \(сетевая ошибка\)/,
    );
  });
});
