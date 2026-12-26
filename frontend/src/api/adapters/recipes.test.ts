import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../generated/types";

const requestMock = vi.fn();
const requestBlobMock = vi.fn();
const uploadImageMock = vi.fn();

vi.mock("../client", () => ({
  authToken: { get: vi.fn(), set: vi.fn(), clear: vi.fn() },
  request: (...args: unknown[]) => requestMock(...args),
  requestBlob: (...args: unknown[]) => requestBlobMock(...args),
}));
vi.mock("./uploads", () => ({
  uploadImage: (...args: unknown[]) => uploadImageMock(...args),
}));

const { createRecipe, listRecipes, updateRecipe, downloadShoppingCart } =
  await import("./recipes");

type RecipeOut = components["schemas"]["RecipeOut"];

const recipe: RecipeOut = {
  id: 1,
  name: "Борщ",
  image: "https://example.com/borsch.jpg",
  text: "Варить час",
  cooking_time: 60,
  tags: [],
  author: {
    id: 1,
    username: "povar",
    first_name: "Иван",
    last_name: "Поваров",
    is_subscribed: false,
    avatar: null,
  },
  ingredients: [],
  blocks: [],
  is_favorited: false,
  is_in_shopping_cart: false,
};

describe("recipes adapter", () => {
  beforeEach(() => {
    requestMock.mockReset();
    requestMock.mockResolvedValue({ count: 0, page: { object_list: [] } });
    requestBlobMock.mockReset();
    uploadImageMock.mockReset();
  });

  it("listRecipes собирает query-параметры", async () => {
    await listRecipes({
      page: 2,
      limit: 6,
      is_favorited: 1,
      author: 3,
      tags: ["завтрак", "ужин"],
    });
    const [path] = requestMock.mock.calls[0] as [string];
    const url = new URLSearchParams(path.split("?")[1] ?? "");
    expect(path.startsWith("/api/v1/recipes/?")).toBe(true);
    expect(url.get("page")).toBe("2");
    expect(url.get("limit")).toBe("6");
    expect(url.get("is_favorited")).toBe("1");
    expect(url.get("author")).toBe("3");
    expect(url.getAll("tags")).toEqual(["завтрак", "ужин"]);
  });

  it("listRecipes без параметров — чистый путь", async () => {
    await listRecipes();
    const firstCall = requestMock.mock.calls[0] as unknown as [string];
    expect(firstCall[0]).toBe("/api/v1/recipes/");
  });

  it("createRecipe: presign + ключ и blocks в теле", async () => {
    uploadImageMock.mockResolvedValue({ object_key: "recipes/1/img.jpg" });
    requestMock.mockResolvedValue(recipe);
    await createRecipe({
      name: "Борщ",
      cooking_time: 60,
      tags: ["обед"],
      ingredients: [{ id: 5, amount: 2 }],
      blocks: [{ kind: "text", text: "Варить час" }],
      file: new File([""], "img.jpg"),
    });
    expect(uploadImageMock).toHaveBeenCalledTimes(1);
    const uploadCall = uploadImageMock.mock.calls[0] as unknown as [
      unknown,
      string,
    ];
    expect(uploadCall[1]).toBe("recipe_image");
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { body: Record<string, unknown>; method: string },
    ];
    expect(path).toBe("/api/v1/recipes/");
    expect(options.method).toBe("POST");
    expect(options.body["image_key"]).toBe("recipes/1/img.jpg");
    expect(options.body["ingredients"]).toEqual([{ id: 5, amount: 2 }]);
    expect(options.body["blocks"]).toEqual([
      { kind: "text", text: "Варить час" },
    ]);
    // Полей text/attachments в payload больше нет.
    expect(options.body["text"]).toBeUndefined();
    expect(options.body["attachments"]).toBeUndefined();
  });

  it("createRecipe без файла и ключа — отклоняется", async () => {
    await expect(
      createRecipe({
        name: "Борщ",
        cooking_time: 1,
        tags: [],
        ingredients: [],
        blocks: [],
      }),
    ).rejects.toThrow("image_key");
    expect(requestMock).not.toHaveBeenCalled();
  });

  it("createRecipe без блоков — отклоняется", async () => {
    await expect(
      createRecipe({
        name: "Борщ",
        cooking_time: 1,
        tags: [],
        ingredients: [],
        image_key: "recipes/1/img.jpg",
        blocks: [],
      }),
    ).rejects.toThrow("блок");
    expect(requestMock).not.toHaveBeenCalled();
  });

  it("updateRecipe добавляет image_key только при передаче файла", async () => {
    uploadImageMock.mockResolvedValue({ object_key: "recipes/1/new.jpg" });
    requestMock.mockResolvedValue(recipe);
    await updateRecipe(1, { name: "Щи", file: new File([""], "new.jpg") });
    const [path, options] = requestMock.mock.calls[0] as [
      string,
      { body: Record<string, unknown>; method: string },
    ];
    expect(path).toBe("/api/v1/recipes/1/");
    expect(options.method).toBe("PATCH");
    expect(options.body["name"]).toBe("Щи");
    expect(options.body["image_key"]).toBe("recipes/1/new.jpg");
    expect(options.body["text"]).toBeUndefined();
    expect(options.body["attachments"]).toBeUndefined();
  });

  it("createRecipe и updateRecipe пробрасывают blocks в payload", async () => {
    requestMock.mockResolvedValue(recipe);
    await createRecipe({
      name: "Борщ",
      cooking_time: 60,
      tags: [],
      ingredients: [{ id: 5, amount: 2 }],
      image_key: "recipes/1/img.jpg",
      blocks: [
        { kind: "text", text: "Варить" },
        { kind: "image", upload_key: "recipes/1/a.avif" },
        { kind: "gallery", items: ["recipes/1/g1.avif", "recipes/1/g2.avif"] },
      ],
    });
    const createCall = requestMock.mock.calls[0] as unknown as [
      string,
      { body: Record<string, unknown> },
    ];
    expect(createCall[1].body["blocks"]).toEqual([
      { kind: "text", text: "Варить" },
      { kind: "image", upload_key: "recipes/1/a.avif" },
      { kind: "gallery", items: ["recipes/1/g1.avif", "recipes/1/g2.avif"] },
    ]);

    await updateRecipe(1, {
      blocks: [
        { kind: "video", upload_key: "recipes/1/clip.mp4" },
        { kind: "video_link", url: "https://youtu.be/dQw4w9WgXcQ" },
      ],
    });
    const updateCall = requestMock.mock.calls[1] as unknown as [
      string,
      { body: Record<string, unknown> },
    ];
    expect(updateCall[1].body["blocks"]).toEqual([
      { kind: "video", upload_key: "recipes/1/clip.mp4" },
      { kind: "video_link", url: "https://youtu.be/dQw4w9WgXcQ" },
    ]);
  });

  it("downloadShoppingCart возвращает blob и имя файла", async () => {
    requestBlobMock.mockResolvedValue({
      blob: new Blob(["list"]),
      filename: "list.txt",
    });
    const download = await downloadShoppingCart();
    expect(requestBlobMock).toHaveBeenCalledWith(
      "/api/v1/recipes/download_shopping_cart/",
    );
    expect(download.filename).toBe("list.txt");
  });
});
