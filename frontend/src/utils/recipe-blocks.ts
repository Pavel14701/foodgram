/**
 * Блоковый редактор рецепта: редакторское состояние блоков и чистые
 * утилиты над ним (перемещение, удаление, сборка payload, валидация
 * "нет блоков-пустышек", prefill из детального ответа, view-модели
 * для единого рендерера).
 *
 * Контракт блоков (payload создания/обновления): text | image | video |
 * video_link | gallery; порядок массива = порядок блоков; минимум 1 блок.
 * Полей text/attachments в payload больше нет. У image-блока есть
 * опциональный `layout` (вариант разметки, дефолт normal).
 */
import { uploadKeyFromUrl } from "../api/adapters/recipes";
import type { RecipeBlockInput } from "../api/adapters/recipes";
import type { RecipeBlockOut } from "../api/adapters/recipes";
import type { RecipeGalleryLayout } from "../api/adapters/recipes";
import type { RecipeImageLayout } from "../api/adapters/recipes";
import type { RecipeLayout } from "../api/adapters/recipes";

/** Статус загрузки файла блока (фото/видео/галерея) через presign. */
export type BlockUploadStatus = "pending" | "uploading" | "done" | "error";

/** Черновик одной картинки внутри блока-галереи. */
export interface GalleryImageDraft {
  localId: string;
  /** null: картинка уже на сервере (prefill), файла локально нет. */
  file: File | null;
  uploadKey: string | null;
  /** object URL локального файла или готовый url с сервера. */
  previewUrl: string | null;
  title: string;
  status: BlockUploadStatus;
  progress: number;
  errorMessage: string;
}

interface RecipeBlockDraftBase {
  localId: string;
}

/**
 * Черновик блока в редакторе. kind="video" хранит переключатель
 * "Файл | Ссылка" в `source`: файл -> payload {kind:"video", upload_key},
 * ссылка -> payload {kind:"video_link", url}.
 */
export type RecipeBlockDraft = RecipeBlockDraftBase &
  (
    | { kind: "text"; text: string }
    | {
        kind: "image";
        file: File | null;
        uploadKey: string | null;
        previewUrl: string | null;
        title: string;
        status: BlockUploadStatus;
        progress: number;
        errorMessage: string;
        /** Вариант разметки фото (переключается в редакторе после загрузки). */
        layout: RecipeImageLayout;
      }
    | {
        kind: "video";
        source: "file" | "link";
        file: File | null;
        uploadKey: string | null;
        previewUrl: string | null;
        title: string;
        status: BlockUploadStatus;
        progress: number;
        errorMessage: string;
        /** Для source="link": введённый URL. */
        url: string;
      }
    | { kind: "video_link"; url: string }
    | {
        kind: "gallery";
        entries: GalleryImageDraft[];
        /** Вариант показа галереи (переключается в редакторе). */
        layout: RecipeGalleryLayout;
      }
  );

/** Подписи видов блоков для карточек редактора и ошибок валидации. */
export const BLOCK_KIND_LABELS: Record<RecipeBlockDraft["kind"], string> = {
  text: "Текст",
  image: "Фото",
  video: "Видео",
  video_link: "Видео-ссылка",
  gallery: "Галерея",
};

/** Подписи вариантов разметки фото-блока (pill-переключатель и бейдж). */
export const IMAGE_LAYOUT_LABELS: Record<RecipeImageLayout, string> = {
  normal: "Обычная",
  wide: "Широкая",
  float_left: "Слева",
  float_right: "Справа",
};

/**
 * Пояснения вариантов разметки для title/tooltip кнопок переключателя
 * (вторичные пояснения: в тултипах, не на странице).
 */
export const IMAGE_LAYOUT_TITLES: Record<RecipeImageLayout, string> = {
  normal: "Компактнее - в колонке текста",
  wide: "Баннер на всю ширину - фото обрежется по высоте",
  float_left: "Фото слева, текст обтекает справа",
  float_right: "Фото справа, текст обтекает слева",
};

/** Порядок вариантов разметки фото в переключателе редактора. */
export const IMAGE_LAYOUT_OPTIONS: readonly RecipeImageLayout[] = [
  "normal",
  "wide",
  "float_left",
  "float_right",
];

/**
 * Guard значения layout фото-блока: поле `layout` в ответе общее с
 * gallery-блоками, чужое/старое значение -> normal (дефолт разметки).
 */
function isImageLayout(candidate: unknown): candidate is RecipeImageLayout {
  return (
    typeof candidate === "string" &&
    IMAGE_LAYOUT_OPTIONS.includes(candidate as RecipeImageLayout)
  );
}

/** Подписи вариантов показа галереи (pill-переключатель). */
export const GALLERY_LAYOUT_LABELS: Record<RecipeGalleryLayout, string> = {
  normal: "Ряд",
  strip: "Лента",
  carousel: "Карусель",
  collage: "Коллаж",
};

/**
 * Пояснения вариантов показа галереи для title/tooltip кнопок
 * переключателя (вторичные пояснения: в тултипах, не на странице).
 */
export const GALLERY_LAYOUT_TITLES: Record<RecipeGalleryLayout, string> = {
  normal: "Ряд - фото по центру, переносятся на новую строку",
  strip: "Лента - одна строка, листается вбок",
  carousel: "Карусель - по одному фото со стрелками",
  collage: "Коллаж - сетка с крупным первым фото",
};

/** Порядок вариантов показа галереи в переключателе редактора. */
export const GALLERY_LAYOUT_OPTIONS: readonly RecipeGalleryLayout[] = [
  "normal",
  "strip",
  "carousel",
  "collage",
];

/**
 * Guard значения layout галереи: в ответе бэка поле общее с image-блоками,
 * чужое/старое значение -> normal (дефолт показа).
 */
export function isGalleryLayout(
  candidate: unknown,
): candidate is RecipeGalleryLayout {
  return (
    typeof candidate === "string" &&
    GALLERY_LAYOUT_OPTIONS.includes(candidate as RecipeGalleryLayout)
  );
}

export function createTextBlockDraft(): Extract<
  RecipeBlockDraft,
  { kind: "text" }
> {
  return { localId: crypto.randomUUID(), kind: "text", text: "" };
}

export function createImageBlockDraft(): Extract<
  RecipeBlockDraft,
  { kind: "image" }
> {
  return {
    localId: crypto.randomUUID(),
    kind: "image",
    file: null,
    uploadKey: null,
    previewUrl: null,
    title: "",
    status: "pending",
    progress: 0,
    errorMessage: "",
    layout: "normal",
  };
}

export function createVideoBlockDraft(): Extract<
  RecipeBlockDraft,
  { kind: "video" }
> {
  return {
    localId: crypto.randomUUID(),
    kind: "video",
    source: "file",
    file: null,
    uploadKey: null,
    previewUrl: null,
    title: "",
    status: "pending",
    progress: 0,
    errorMessage: "",
    url: "",
  };
}

export function createGalleryBlockDraft(): Extract<
  RecipeBlockDraft,
  { kind: "gallery" }
> {
  return {
    localId: crypto.randomUUID(),
    kind: "gallery",
    entries: [],
    layout: "normal",
  };
}

/** Неблочный вид "видео по ссылке" убран: ссылка: отдельный kind. */
export function isHttpsUrl(candidate: string): boolean {
  try {
    return new URL(candidate).protocol === "https:";
  } catch {
    return false;
  }
}

/** Блок заполнен и готов к публикации (не "пустышка", загрузки завершены). */
export function isBlockReady(block: RecipeBlockDraft): boolean {
  switch (block.kind) {
    case "text":
      return block.text.trim() !== "";
    case "image":
      return block.status === "done" && block.uploadKey !== null;
    case "video":
      if (block.source === "link") {
        return isHttpsUrl(block.url.trim());
      }
      return block.status === "done" && block.uploadKey !== null;
    case "video_link":
      return isHttpsUrl(block.url.trim());
    case "gallery":
      return (
        block.entries.length > 0 &&
        block.entries.every(
          (entry) => entry.status === "done" && entry.uploadKey !== null,
        )
      );
  }
}

/** Первый незаполненный блок (для сообщения валидации); все готовы -> null. */
export function findFirstIncompleteBlock(
  blocks: readonly RecipeBlockDraft[],
): RecipeBlockDraft | null {
  return blocks.find((block) => !isBlockReady(block)) ?? null;
}

/**
 * Конкретное сообщение о незаполненном блоке для валидации:
 * "Блок N: заполните текст / загрузите файл / укажите ссылку".
 */
export function blockIncompleteMessage(
  block: RecipeBlockDraft,
  position: number,
): string {
  const label = `Блок ${String(position + 1)}`;
  switch (block.kind) {
    case "text":
      return `${label}: заполните текст`;
    case "image":
      return `${label}: загрузите файл`;
    case "video":
      return block.source === "link"
        ? `${label}: укажите ссылку`
        : `${label}: загрузите файл`;
    case "video_link":
      return `${label}: укажите ссылку`;
    case "gallery":
      return `${label}: добавьте фото в галерею`;
  }
}

/** Файл блока сейчас заливается в хранилище. */
export function isBlockUploading(block: RecipeBlockDraft): boolean {
  if (block.kind === "gallery") {
    return block.entries.some((entry) => entry.status === "uploading");
  }
  if (block.kind === "image" || block.kind === "video") {
    return block.status === "uploading";
  }
  return false;
}

/** В блоке есть файл, загрузка которого не удалась. */
export function isBlockFailed(block: RecipeBlockDraft): boolean {
  if (block.kind === "gallery") {
    return block.entries.some((entry) => entry.status === "error");
  }
  if (block.kind === "image" || block.kind === "video") {
    return block.status === "error";
  }
  return false;
}

/**
 * Payload blocks из редакторского состояния. Есть хотя бы один блок-пустышка
 * (или список пуст) -> null: публикацию нужно заблокировать валидацией.
 * Блоки с ошибкой загрузки/незавершённой загрузкой тоже не проходят.
 */
export function buildRecipeBlocksPayload(
  blocks: readonly RecipeBlockDraft[],
): RecipeBlockInput[] | null {
  if (blocks.length === 0) {
    return null;
  }
  const payload: RecipeBlockInput[] = [];
  for (const block of blocks) {
    if (!isBlockReady(block)) {
      return null;
    }
    switch (block.kind) {
      case "text":
        payload.push({ kind: "text", text: block.text });
        break;
      case "image":
        // layout опционален по контракту: normal (дефолт бэка) не отправляем.
        payload.push({
          kind: "image",
          upload_key: block.uploadKey ?? "",
          ...(block.layout !== "normal" ? { layout: block.layout } : {}),
        });
        break;
      case "video":
        if (block.source === "link") {
          payload.push({ kind: "video_link", url: block.url.trim() });
        } else {
          payload.push({ kind: "video", upload_key: block.uploadKey ?? "" });
        }
        break;
      case "video_link":
        payload.push({ kind: "video_link", url: block.url.trim() });
        break;
      case "gallery": {
        const uploadKeys: string[] = [];
        for (const entry of block.entries) {
          uploadKeys.push(entry.uploadKey ?? "");
        }
        // layout опционален по контракту: normal (дефолт бэка) не отправляем.
        payload.push({
          kind: "gallery",
          items: uploadKeys,
          ...(block.layout !== "normal" ? { layout: block.layout } : {}),
        });
        break;
      }
    }
  }
  return payload;
}

/** Перемещение блока на одну позицию вверх/вниз; на границе: без изменений. */
export function moveRecipeBlock<T extends RecipeBlockDraft>(
  blocks: readonly T[],
  localId: string,
  direction: "up" | "down",
): T[] {
  const from = blocks.findIndex((block) => block.localId === localId);
  if (from < 0) {
    return [...blocks];
  }
  const to = direction === "up" ? from - 1 : from + 1;
  if (to < 0 || to >= blocks.length) {
    return [...blocks];
  }
  const next = [...blocks];
  const moving = next[from];
  const neighbor = next[to];
  if (moving === undefined || neighbor === undefined) {
    return [...blocks];
  }
  next[from] = neighbor;
  next[to] = moving;
  return next;
}

/** Удаление блока по localId. */
export function removeRecipeBlock<T extends RecipeBlockDraft>(
  blocks: readonly T[],
  localId: string,
): T[] {
  return blocks.filter((block) => block.localId !== localId);
}

/** Filename из публичного URL хранилища (последний сегмент пути). */
function titleFromUrl(url: string, fallback: string): string {
  return url.split("/").at(-1) ?? fallback;
}

/** Prefill редактора из blocks детального ответа (файлы уже на сервере). */
export function blocksDraftsFromRecipe(
  blocks: readonly RecipeBlockOut[],
): RecipeBlockDraft[] {
  return blocks.map((block) => {
    switch (block.kind) {
      case "text":
        return {
          localId: `block-${String(block.id)}`,
          kind: "text",
          text: block.text ?? "",
        };
      case "image": {
        const url = block.url ?? "";
        return {
          localId: `block-${String(block.id)}`,
          kind: "image",
          file: null,
          uploadKey: uploadKeyFromUrl(url),
          previewUrl: url,
          title: titleFromUrl(url, "фото"),
          status: "done",
          progress: 100,
          errorMessage: "",
          // layout общий с gallery-блоками: чужое значение -> normal.
          layout: isImageLayout(block.layout) ? block.layout : "normal",
        };
      }
      case "video": {
        const url = block.url ?? "";
        return {
          localId: `block-${String(block.id)}`,
          kind: "video",
          source: "file",
          file: null,
          uploadKey: uploadKeyFromUrl(url),
          previewUrl: null,
          title: titleFromUrl(url, "видео"),
          status: "done",
          progress: 100,
          errorMessage: "",
          url,
        };
      }
      case "video_link":
        return {
          localId: `block-${String(block.id)}`,
          kind: "video_link",
          url: block.url ?? "",
        };
      case "gallery":
        return {
          localId: `block-${String(block.id)}`,
          kind: "gallery",
          entries: (block.items ?? []).map((entry) => ({
            localId: `gallery-${String(entry.id)}`,
            file: null,
            uploadKey: uploadKeyFromUrl(entry.url),
            previewUrl: entry.url,
            title: titleFromUrl(entry.url, "фото"),
            status: "done",
            progress: 100,
            errorMessage: "",
          })),
          // layout общий с image-блоками: чужое значение -> normal.
          layout: isGalleryLayout(block.layout) ? block.layout : "normal",
        };
    }
  });
}

// -- View-модели единого рендерера (страница рецепта и предпросмотр) --

/** Одна картинка галереи для рендера. */
export interface GalleryImageView {
  key: string;
  url: string;
}

/**
 * Развёрнутое содержимое одного блока для рендера. Единый рендерер
 * (страница рецепта и предпросмотр формы) потребляет именно эти модели,
 * поэтому превью выглядит ровно как опубликованная страница.
 */
export interface RecipeBlockView {
  key: string;
  kind: "text" | "image" | "video" | "video_link" | "gallery";
  /** kind="text": исходный markdown. */
  text: string;
  /** kind="image"|"video"|"video_link": готовый src (url/object URL). */
  url: string;
  /** kind="gallery": картинки в порядке следования. */
  galleryUrls: GalleryImageView[];
  /**
   * Вариант разметки: у image: RecipeImageLayout (рендерер выбирает им
   * классы normal/wide/float_left/float_right), у gallery: вариант показа
   * (normal/strip/carousel/collage); у остальных видов: normal.
   */
  layout: RecipeLayout;
}

/** View-модели из blocks детального ответа (сортировка по `order`). */
export function blockViewsFromOuts(
  blocks: readonly RecipeBlockOut[],
): RecipeBlockView[] {
  const ordered = [...blocks].sort(
    (first, second) => first.order - second.order,
  );
  return ordered.map((block) => {
    switch (block.kind) {
      case "text":
        return {
          key: `block-${String(block.id)}`,
          kind: "text",
          text: block.text ?? "",
          url: "",
          galleryUrls: [],
          layout: "normal",
        };
      case "image":
        return {
          key: `block-${String(block.id)}`,
          kind: "image",
          text: "",
          url: block.url ?? "",
          galleryUrls: [],
          layout: block.layout ?? "normal",
        };
      case "video":
        return {
          key: `block-${String(block.id)}`,
          kind: "video",
          text: "",
          url: block.url ?? "",
          galleryUrls: [],
          layout: "normal",
        };
      case "video_link":
        return {
          key: `block-${String(block.id)}`,
          kind: "video_link",
          text: "",
          url: block.url ?? "",
          galleryUrls: [],
          layout: "normal",
        };
      case "gallery":
        return {
          key: `block-${String(block.id)}`,
          kind: "gallery",
          text: "",
          url: "",
          galleryUrls: (block.items ?? []).map((entry) => ({
            key: `gallery-${String(entry.id)}`,
            url: entry.url,
          })),
          layout: isGalleryLayout(block.layout) ? block.layout : "normal",
        };
    }
  });
}

/**
 * View-модели из редакторского состояния для предпросмотра. Незаполненные
 * блоки пропускаются (предпросмотр открывается только после валидации,
 * но функция не должна падать на промежуточных состояниях).
 */
export function blockViewsFromDrafts(
  blocks: readonly RecipeBlockDraft[],
): RecipeBlockView[] {
  const views: RecipeBlockView[] = [];
  for (const block of blocks) {
    switch (block.kind) {
      case "text":
        if (block.text.trim() === "") break;
        views.push({
          key: block.localId,
          kind: "text",
          text: block.text,
          url: "",
          galleryUrls: [],
          layout: "normal",
        });
        break;
      case "image": {
        if (block.status !== "done" || block.uploadKey === null) break;
        const url = block.previewUrl ?? "";
        if (url === "") break;
        views.push({
          key: block.localId,
          kind: "image",
          text: "",
          url,
          galleryUrls: [],
          layout: block.layout,
        });
        break;
      }
      case "video": {
        if (block.source === "link") {
          const candidate = block.url.trim();
          if (!isHttpsUrl(candidate)) break;
          views.push({
            key: block.localId,
            kind: "video_link",
            text: "",
            url: candidate,
            galleryUrls: [],
            layout: "normal",
          });
          break;
        }
        if (block.status !== "done" || block.uploadKey === null) break;
        const url = block.previewUrl ?? "";
        if (url === "") break;
        views.push({
          key: block.localId,
          kind: "video",
          text: "",
          url,
          galleryUrls: [],
          layout: "normal",
        });
        break;
      }
      case "video_link": {
        const candidate = block.url.trim();
        if (!isHttpsUrl(candidate)) break;
        views.push({
          key: block.localId,
          kind: "video_link",
          text: "",
          url: candidate,
          galleryUrls: [],
          layout: "normal",
        });
        break;
      }
      case "gallery": {
        const readyUrls: GalleryImageView[] = [];
        for (const entry of block.entries) {
          if (entry.status !== "done" || entry.uploadKey === null) continue;
          const url = entry.previewUrl ?? "";
          if (url === "") continue;
          readyUrls.push({ key: entry.localId, url });
        }
        if (readyUrls.length === 0) break;
        views.push({
          key: block.localId,
          kind: "gallery",
          text: "",
          url: "",
          galleryUrls: readyUrls,
          layout: block.layout,
        });
        break;
      }
    }
  }
  return views;
}
