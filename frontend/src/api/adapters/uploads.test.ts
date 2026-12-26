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

const { uploadImage, uploadAttachment, convertImageToAvif } =
  await import("./uploads");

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

// ── AVIF-конвертер ────────────────────────────────────────────────────────

interface FakeConvertOptions {
  type: string;
  quality?: number;
}

const closeBitmapMock = vi.fn();
const fakeBitmap = {
  width: 4,
  height: 4,
  close: closeBitmapMock,
} as unknown as ImageBitmap;

/** Стаб OffscreenCanvas + createImageBitmap: браузер «умеет» AVIF. */
function stubAvifCanvas(converted: Blob | null): {
  convertCalls: FakeConvertOptions[];
} {
  const convertCalls: FakeConvertOptions[] = [];
  class FakeOffscreenCanvas {
    width: number;
    height: number;
    constructor(width: number, height: number) {
      this.width = width;
      this.height = height;
    }
    getContext = (): { drawImage: () => void } | null => {
      return { drawImage: () => undefined };
    };
    convertToBlob(options: FakeConvertOptions): Promise<Blob> {
      convertCalls.push(options);
      if (converted === null) {
        return Promise.reject(new TypeError("unsupported type"));
      }
      return Promise.resolve(converted);
    }
  }
  vi.stubGlobal("OffscreenCanvas", FakeOffscreenCanvas);
  vi.stubGlobal("createImageBitmap", vi.fn().mockResolvedValue(fakeBitmap));
  return { convertCalls };
}

describe("convertImageToAvif (мок canvas)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("jpeg → AVIF: тип, имя .avif, quality 0.82, bitmap закрывается", async () => {
    const avifBlob = new Blob([new Uint8Array(5)], { type: "image/avif" });
    const { convertCalls } = stubAvifCanvas(avifBlob);
    const file = new File([new Uint8Array(20)], "photo.jpg", {
      type: "image/jpeg",
    });
    const converted = await convertImageToAvif(file);
    expect(converted).not.toBeNull();
    expect(converted?.type).toBe("image/avif");
    expect(converted?.name).toBe("photo.avif");
    expect(converted?.size).toBe(5);
    expect(convertCalls[0]?.type).toBe("image/avif");
    expect(convertCalls[0]?.quality).toBe(0.82);
    expect(closeBitmapMock).toHaveBeenCalled();
  });

  it("png и webp конвертируются, gif — нет (createImageBitmap не вызывается)", async () => {
    const avifBlob = new Blob([new Uint8Array(5)], { type: "image/avif" });
    stubAvifCanvas(avifBlob);
    const createImageBitmapMock = globalThis.createImageBitmap as ReturnType<
      typeof vi.fn
    >;
    const png = await convertImageToAvif(
      new File([new Uint8Array(20)], "a.png", { type: "image/png" }),
    );
    expect(png?.type).toBe("image/avif");
    const webp = await convertImageToAvif(
      new File([new Uint8Array(20)], "b.webp", { type: "image/webp" }),
    );
    expect(webp?.type).toBe("image/avif");
    const callsBeforeGif = createImageBitmapMock.mock.calls.length;
    const gif = await convertImageToAvif(
      new File([new Uint8Array(20)], "c.gif", { type: "image/gif" }),
    );
    expect(gif).toBeNull();
    // gif не декодируется — createImageBitmap для него не звался
    expect(createImageBitmapMock.mock.calls.length).toBe(callsBeforeGif);
  });

  it("браузер не умеет AVIF (toBlob вернул png) — оригинал как есть", async () => {
    const pngFallback = new Blob([new Uint8Array(5)], { type: "image/png" });
    stubAvifCanvas(pngFallback);
    const file = new File([new Uint8Array(20)], "photo.jpg", {
      type: "image/jpeg",
    });
    expect(await convertImageToAvif(file)).toBeNull();
  });

  it("конвертация бросила ошибку — оригинал как есть", async () => {
    stubAvifCanvas(null);
    const file = new File([new Uint8Array(20)], "photo.jpg", {
      type: "image/jpeg",
    });
    expect(await convertImageToAvif(file)).toBeNull();
  });

  it("AVIF вышел не меньше оригинала — оригинал как есть", async () => {
    const bigAvif = new Blob([new Uint8Array(50)], { type: "image/avif" });
    stubAvifCanvas(bigAvif);
    const file = new File([new Uint8Array(20)], "photo.jpg", {
      type: "image/jpeg",
    });
    expect(await convertImageToAvif(file)).toBeNull();
  });

  it("нет createImageBitmap — оригинал как есть", async () => {
    vi.stubGlobal("createImageBitmap", undefined);
    const file = new File([new Uint8Array(20)], "photo.jpg", {
      type: "image/jpeg",
    });
    expect(await convertImageToAvif(file)).toBeNull();
  });

  it("fallback на DOM-канвас: toBlob(null) — оригинал как есть", async () => {
    vi.stubGlobal("createImageBitmap", vi.fn().mockResolvedValue(fakeBitmap));
    const realCreateElement = document.createElement.bind(document);
    const createElementSpy = vi
      .spyOn(document, "createElement")
      .mockImplementation((tagName: string) => {
        if (tagName === "canvas") {
          return {
            width: 0,
            height: 0,
            getContext: () => ({ drawImage: () => undefined }),
            toBlob: (callback: (blob: Blob | null) => void) => {
              callback(null);
            },
          } as unknown as HTMLCanvasElement;
        }
        return realCreateElement(tagName);
      });
    const file = new File([new Uint8Array(20)], "photo.jpg", {
      type: "image/jpeg",
    });
    expect(await convertImageToAvif(file)).toBeNull();
    createElementSpy.mockRestore();
  });

  it("fallback на DOM-канвас: toBlob вернул AVIF — конвертация удалась", async () => {
    vi.stubGlobal("createImageBitmap", vi.fn().mockResolvedValue(fakeBitmap));
    const avifBlob = new Blob([new Uint8Array(5)], { type: "image/avif" });
    const realCreateElement = document.createElement.bind(document);
    const createElementSpy = vi
      .spyOn(document, "createElement")
      .mockImplementation((tagName: string) => {
        if (tagName === "canvas") {
          return {
            width: 0,
            height: 0,
            getContext: () => ({ drawImage: () => undefined }),
            toBlob: (
              callback: (blob: Blob | null) => void,
              type?: string,
              quality?: number,
            ) => {
              expect(type).toBe("image/avif");
              expect(quality).toBe(0.82);
              callback(avifBlob);
            },
          } as unknown as HTMLCanvasElement;
        }
        return realCreateElement(tagName);
      });
    const file = new File([new Uint8Array(20)], "photo.jpg", {
      type: "image/jpeg",
    });
    const converted = await convertImageToAvif(file);
    expect(converted?.type).toBe("image/avif");
    createElementSpy.mockRestore();
  });
});

// ── uploadAttachment (вложения рецепта) ──────────────────────────────────

describe("uploadAttachment", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    requestMock.mockReset();
    fetchMock.mockReset();
  });

  function stubXhr(): void {
    class FakeXHR {
      status = 200;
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

  it("видео > 100 МБ — ошибка без presign", async () => {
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

  it("картинка > 10 МБ — ошибка без presign", async () => {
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

  it("видео уходит как есть: presign → PUT с прогрессом и без Authorization", async () => {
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
});
