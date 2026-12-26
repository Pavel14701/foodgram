import { describe, expect, it } from "vitest";
import type { RecipeBlockOut } from "../api";
import {
  BLOCK_KIND_LABELS,
  blockIncompleteMessage,
  blockViewsFromDrafts,
  blockViewsFromOuts,
  blocksDraftsFromRecipe,
  buildRecipeBlocksPayload,
  createGalleryBlockDraft,
  createImageBlockDraft,
  createTextBlockDraft,
  createVideoBlockDraft,
  findFirstIncompleteBlock,
  isBlockReady,
  isBlockFailed,
  isBlockUploading,
  isHttpsUrl,
  moveRecipeBlock,
  removeRecipeBlock,
} from "./recipe-blocks";
import type { GalleryImageDraft, RecipeBlockDraft } from "./recipe-blocks";

/** Готовый файловый черновик (уже залит через presign). */
function uploadedImageDraft(localId: string): RecipeBlockDraft {
  return {
    localId,
    kind: "image",
    file: null,
    uploadKey: `recipes/1/${localId}.avif`,
    previewUrl: `https://storage.example.com/recipes/1/${localId}.avif`,
    title: `${localId}.avif`,
    status: "done",
    progress: 100,
    errorMessage: "",
  };
}

function readyGalleryEntry(localId: string): GalleryImageDraft {
  return {
    localId,
    file: null,
    uploadKey: `recipes/1/${localId}.avif`,
    previewUrl: `https://storage.example.com/recipes/1/${localId}.avif`,
    title: `${localId}.avif`,
    status: "done",
    progress: 100,
    errorMessage: "",
  };
}

const textBlock = (
  text: string,
): Extract<RecipeBlockDraft, { kind: "text" }> => ({
  ...createTextBlockDraft(),
  text,
});

describe("isHttpsUrl", () => {
  it("принимает только https", () => {
    expect(isHttpsUrl("https://example.com/video")).toBe(true);
    expect(isHttpsUrl("http://example.com/video")).toBe(false);
    expect(isHttpsUrl("ftp://example.com/video")).toBe(false);
    expect(isHttpsUrl("не ссылка")).toBe(false);
    expect(isHttpsUrl("")).toBe(false);
  });
});

describe("фабрики блоков", () => {
  it("создают пустышки с уникальными localId", () => {
    const text = createTextBlockDraft();
    const image = createImageBlockDraft();
    const video = createVideoBlockDraft();
    const gallery = createGalleryBlockDraft();
    expect(text.kind).toBe("text");
    expect(image.kind).toBe("image");
    expect(image.status).toBe("pending");
    expect(video.kind).toBe("video");
    expect(video.source).toBe("file");
    expect(gallery.kind).toBe("gallery");
    expect(gallery.entries).toEqual([]);
    const allLocalIds = [text, image, video, gallery].map(
      (block) => block.localId,
    );
    expect(new Set(allLocalIds).size).toBe(allLocalIds.length);
  });

  it("подписи видов блоков определены для всех kinds", () => {
    expect(BLOCK_KIND_LABELS.text).toBe("Текст");
    expect(BLOCK_KIND_LABELS.image).toBe("Фото");
    expect(BLOCK_KIND_LABELS.video).toBe("Видео");
    expect(BLOCK_KIND_LABELS.video_link).toBe("Видео-ссылка");
    expect(BLOCK_KIND_LABELS.gallery).toBe("Галерея");
  });
});

describe("isBlockReady / findFirstIncompleteBlock (валидация «нет пустышек»)", () => {
  it("текст пустой → не готов; непустой → готов", () => {
    expect(isBlockReady(textBlock("   "))).toBe(false);
    expect(isBlockReady(textBlock("Жарим блины"))).toBe(true);
  });

  it("фото без uploadKey или с незавершённой загрузкой → не готов", () => {
    expect(
      isBlockReady({
        ...createImageBlockDraft(),
        status: "uploading",
        uploadKey: null,
      }),
    ).toBe(false);
    expect(
      isBlockReady({
        ...createImageBlockDraft(),
        status: "error",
        uploadKey: null,
      }),
    ).toBe(false);
    expect(isBlockReady(uploadedImageDraft("a"))).toBe(true);
  });

  it("видео-файл требует загрузки, ссылка — валидного https", () => {
    expect(
      isBlockReady({ ...createVideoBlockDraft(), status: "uploading" }),
    ).toBe(false);
    expect(
      isBlockReady({
        ...createVideoBlockDraft(),
        source: "link",
        url: "http://example.com/v",
      }),
    ).toBe(false);
    expect(
      isBlockReady({
        ...createVideoBlockDraft(),
        source: "link",
        url: "https://example.com/v",
      }),
    ).toBe(true);
    expect(
      isBlockReady({
        ...createVideoBlockDraft(),
        status: "done",
        uploadKey: "recipes/1/v.mp4",
      }),
    ).toBe(true);
  });

  it("видео-ссылка требует валидного https", () => {
    expect(isBlockReady({ localId: "v", kind: "video_link", url: "" })).toBe(
      false,
    );
    expect(
      isBlockReady({
        localId: "v",
        kind: "video_link",
        url: "https://vimeo.com/76979871",
      }),
    ).toBe(true);
  });

  it("галерея без картинок или с незагруженной → не готова", () => {
    expect(isBlockReady(createGalleryBlockDraft())).toBe(false);
    expect(
      isBlockReady({
        localId: "g",
        kind: "gallery",
        entries: [
          readyGalleryEntry("e1"),
          {
            ...readyGalleryEntry("e2"),
            status: "uploading",
            uploadKey: null,
          },
        ],
      }),
    ).toBe(false);
    expect(
      isBlockReady({
        localId: "g",
        kind: "gallery",
        entries: [readyGalleryEntry("e1"), readyGalleryEntry("e2")],
      }),
    ).toBe(true);
  });

  it("findFirstIncompleteBlock возвращает первую пустышку или null", () => {
    const blocks = [
      textBlock("Готовый текст"),
      createImageBlockDraft(),
      textBlock("Ещё текст"),
    ];
    const incomplete = findFirstIncompleteBlock(blocks);
    expect(incomplete?.kind).toBe("image");
    expect(findFirstIncompleteBlock([textBlock("Ок")])).toBeNull();
  });
});

describe("blockIncompleteMessage (конкретные сообщения валидации)", () => {
  it("сообщения по видам блоков с номером позиции", () => {
    expect(blockIncompleteMessage(textBlock("  "), 0)).toBe(
      "Блок 1: заполните текст",
    );
    expect(blockIncompleteMessage(createImageBlockDraft(), 1)).toBe(
      "Блок 2: загрузите файл",
    );
    expect(blockIncompleteMessage(createVideoBlockDraft(), 2)).toBe(
      "Блок 3: загрузите файл",
    );
    expect(
      blockIncompleteMessage(
        { ...createVideoBlockDraft(), source: "link" },
        2,
      ),
    ).toBe("Блок 3: укажите ссылку");
    expect(
      blockIncompleteMessage({ localId: "v", kind: "video_link", url: "" }, 3),
    ).toBe("Блок 4: укажите ссылку");
    expect(blockIncompleteMessage(createGalleryBlockDraft(), 4)).toBe(
      "Блок 5: добавьте фото в галерею",
    );
  });

  it("isBlockUploading / isBlockFailed по видам блоков", () => {
    expect(isBlockUploading(textBlock("ок"))).toBe(false);
    expect(
      isBlockUploading({ ...createImageBlockDraft(), status: "uploading" }),
    ).toBe(true);
    expect(
      isBlockUploading({
        localId: "g",
        kind: "gallery",
        entries: [{ ...readyGalleryEntry("e"), status: "uploading" }],
      }),
    ).toBe(true);
    expect(isBlockFailed(textBlock("ок"))).toBe(false);
    expect(
      isBlockFailed({ ...createImageBlockDraft(), status: "error" }),
    ).toBe(true);
    expect(
      isBlockFailed({
        localId: "g",
        kind: "gallery",
        entries: [{ ...readyGalleryEntry("e"), status: "error" }],
      }),
    ).toBe(true);
  });
});

describe("buildRecipeBlocksPayload (сборка payload из состояния блоков)", () => {
  it("собирает полный набор блоков в порядке массива", () => {
    const blocks: RecipeBlockDraft[] = [
      textBlock("## Шаг 1\nЖарим"),
      uploadedImageDraft("photo1"),
      {
        ...createVideoBlockDraft(),
        status: "done",
        uploadKey: "recipes/1/clip.mp4",
      },
      {
        ...createVideoBlockDraft(),
        source: "link",
        url: " https://www.youtube.com/watch?v=gKQHCU-8Hgw ",
      },
      {
        localId: "vl",
        kind: "video_link",
        url: "https://vimeo.com/76979871",
      },
      {
        localId: "g",
        kind: "gallery",
        entries: [readyGalleryEntry("g1"), readyGalleryEntry("g2")],
      },
    ];
    const payload = buildRecipeBlocksPayload(blocks);
    expect(payload).toEqual([
      { kind: "text", text: "## Шаг 1\nЖарим" },
      { kind: "image", upload_key: "recipes/1/photo1.avif" },
      { kind: "video", upload_key: "recipes/1/clip.mp4" },
      {
        kind: "video_link",
        url: "https://www.youtube.com/watch?v=gKQHCU-8Hgw",
      },
      { kind: "video_link", url: "https://vimeo.com/76979871" },
      {
        kind: "gallery",
        items: ["recipes/1/g1.avif", "recipes/1/g2.avif"],
      },
    ]);
  });

  it("пустой список → null (минимум 1 блок)", () => {
    expect(buildRecipeBlocksPayload([])).toBeNull();
  });

  it("любая пустышка → null", () => {
    expect(buildRecipeBlocksPayload([textBlock("")])).toBeNull();
    expect(buildRecipeBlocksPayload([createImageBlockDraft()])).toBeNull();
    expect(buildRecipeBlocksPayload([createGalleryBlockDraft()])).toBeNull();
    expect(
      buildRecipeBlocksPayload([textBlock("ок"), createVideoBlockDraft()]),
    ).toBeNull();
  });

  it("видео-блок с невалидной ссылкой → null", () => {
    expect(
      buildRecipeBlocksPayload([
        {
          ...createVideoBlockDraft(),
          source: "link",
          url: "http://example.com/v",
        },
      ]),
    ).toBeNull();
  });
});

describe("moveRecipeBlock / removeRecipeBlock", () => {
  const blocks: Extract<RecipeBlockDraft, { kind: "text" }>[] = [
    textBlock("А"),
    textBlock("Б"),
    textBlock("В"),
  ];

  it("перемещение вниз меняет блоки местами", () => {
    const moved = moveRecipeBlock(blocks, blocks[1]?.localId ?? "", "down");
    expect(moved.map((block) => block.text)).toEqual(["А", "В", "Б"]);
  });

  it("перемещение вверх меняет блоки местами", () => {
    const moved = moveRecipeBlock(blocks, blocks[2]?.localId ?? "", "up");
    expect(moved.map((block) => block.text)).toEqual(["А", "В", "Б"]);
  });

  it("на границах порядок не меняется (и исходный не мутируется)", () => {
    const first = blocks[0]?.localId ?? "";
    expect(
      moveRecipeBlock(blocks, first, "up").map((block) => block.text),
    ).toEqual(["А", "Б", "В"]);
    const last = blocks[2]?.localId ?? "";
    expect(
      moveRecipeBlock(blocks, last, "down").map((block) => block.text),
    ).toEqual(["А", "Б", "В"]);
    expect(blocks.map((block) => block.text)).toEqual(["А", "Б", "В"]);
  });

  it("неизвестный localId — без изменений", () => {
    expect(moveRecipeBlock(blocks, "nope", "up")).toHaveLength(3);
  });

  it("удаление убирает только целевой блок", () => {
    const target = blocks[1]?.localId ?? "";
    const rest = removeRecipeBlock(blocks, target);
    expect(rest.map((block) => block.text)).toEqual(["А", "В"]);
    expect(blocks).toHaveLength(3);
  });
});

describe("blocksDraftsFromRecipe (prefill из детального ответа)", () => {
  const serverBlocks: RecipeBlockOut[] = [
    { id: 11, kind: "text", order: 0, text: "Первый шаг" },
    {
      id: 12,
      kind: "image",
      order: 1,
      url: "https://storage.example.com/recipes/1/photo.avif",
    },
    {
      id: 13,
      kind: "video",
      order: 2,
      url: "https://storage.example.com/recipes/1/clip.mp4",
    },
    {
      id: 14,
      kind: "video_link",
      order: 3,
      url: "https://youtu.be/dQw4w9WgXcQ",
    },
    {
      id: 15,
      kind: "gallery",
      order: 4,
      items: [
        {
          id: 21,
          url: "https://storage.example.com/recipes/1/g1.avif",
          order: 0,
        },
        {
          id: 22,
          url: "https://storage.example.com/recipes/1/g2.avif",
          order: 1,
        },
      ],
    },
  ];

  it("разворачивает все виды блоков в готовые черновики", () => {
    const drafts = blocksDraftsFromRecipe(serverBlocks);
    expect(drafts).toHaveLength(5);
    expect(drafts[0]).toMatchObject({ kind: "text", text: "Первый шаг" });
    expect(drafts[1]).toMatchObject({
      kind: "image",
      uploadKey: "recipes/1/photo.avif",
      previewUrl: "https://storage.example.com/recipes/1/photo.avif",
      status: "done",
    });
    expect(drafts[2]).toMatchObject({
      kind: "video",
      source: "file",
      uploadKey: "recipes/1/clip.mp4",
      status: "done",
    });
    expect(drafts[3]).toMatchObject({
      kind: "video_link",
      url: "https://youtu.be/dQw4w9WgXcQ",
    });
    const gallery = drafts[4];
    expect(gallery?.kind).toBe("gallery");
    if (gallery?.kind !== "gallery") {
      throw new Error("ожидался блок-галерея");
    }
    expect(gallery.entries).toHaveLength(2);
    expect(gallery.entries[0]).toMatchObject({
      uploadKey: "recipes/1/g1.avif",
      status: "done",
    });
  });

  it("prefill проходит валидацию и собирается в payload", () => {
    const drafts = blocksDraftsFromRecipe(serverBlocks);
    expect(findFirstIncompleteBlock(drafts)).toBeNull();
    const payload = buildRecipeBlocksPayload(drafts);
    expect(payload).toEqual([
      { kind: "text", text: "Первый шаг" },
      { kind: "image", upload_key: "recipes/1/photo.avif" },
      { kind: "video", upload_key: "recipes/1/clip.mp4" },
      { kind: "video_link", url: "https://youtu.be/dQw4w9WgXcQ" },
      {
        kind: "gallery",
        items: ["recipes/1/g1.avif", "recipes/1/g2.avif"],
      },
    ]);
  });
});

describe("blockViewsFromOuts / blockViewsFromDrafts (view-модели рендерера)", () => {
  it("маппит блоки сервера в view-модели", () => {
    const views = blockViewsFromOuts([
      { id: 1, kind: "text", order: 0, text: "**Жирный**" },
      {
        id: 2,
        kind: "image",
        order: 1,
        url: "https://storage.example.com/a.avif",
      },
      {
        id: 3,
        kind: "video_link",
        order: 2,
        url: "https://vimeo.com/76979871",
      },
    ]);
    expect(views).toEqual([
      {
        key: "block-1",
        kind: "text",
        text: "**Жирный**",
        url: "",
        galleryUrls: [],
      },
      {
        key: "block-2",
        kind: "image",
        text: "",
        url: "https://storage.example.com/a.avif",
        galleryUrls: [],
      },
      {
        key: "block-3",
        kind: "video_link",
        text: "",
        url: "https://vimeo.com/76979871",
        galleryUrls: [],
      },
    ]);
  });

  it("из черновиков пропускает пустышки и готовые переводит в views", () => {
    const drafts: RecipeBlockDraft[] = [
      textBlock(""),
      uploadedImageDraft("ok"),
      {
        ...createVideoBlockDraft(),
        source: "link",
        url: "https://example.com/video",
      },
      { localId: "vl", kind: "video_link", url: "https://vimeo.com/1" },
      createGalleryBlockDraft(),
    ];
    const views = blockViewsFromDrafts(drafts);
    expect(views.map((view) => view.kind)).toEqual([
      "image",
      "video_link",
      "video_link",
    ]);
    expect(views[1]?.url).toBe("https://example.com/video");
  });

  it("галерея из черновиков собирает только готовые картинки", () => {
    const drafts: RecipeBlockDraft[] = [
      {
        localId: "g",
        kind: "gallery",
        entries: [readyGalleryEntry("e1"), readyGalleryEntry("e2")],
      },
    ];
    const views = blockViewsFromDrafts(drafts);
    expect(views).toHaveLength(1);
    expect(views[0]?.galleryUrls.map((image) => image.key)).toEqual([
      "e1",
      "e2",
    ]);
  });
});
