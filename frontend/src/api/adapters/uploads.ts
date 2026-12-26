import { request } from "../client";
import type { components } from "../generated/types";

type Schemas = components["schemas"];

export type UploadPurpose = Schemas["PresignUploadIn"]["purpose"];

/** Все content_type presign-контракта (картинки incl. avif + видео mp4/webm). */
export type AttachmentContentType = Schemas["PresignUploadIn"]["content_type"];

export const ATTACHMENT_IMAGE_CONTENT_TYPES: readonly AttachmentContentType[] =
  ["image/jpeg", "image/png", "image/webp", "image/avif"];
export const ATTACHMENT_VIDEO_CONTENT_TYPES: readonly AttachmentContentType[] =
  ["video/mp4", "video/webm"];

/** Лимиты вложений по контракту: картинки ≤ 10MB, видео ≤ 100MB. */
export const MAX_ATTACHMENT_IMAGE_BYTES = 10 * 1024 * 1024;
export const MAX_ATTACHMENT_VIDEO_BYTES = 100 * 1024 * 1024;

const ALLOWED_CONTENT_TYPES: readonly AttachmentContentType[] = [
  "image/png",
  "image/jpeg",
  "image/webp",
  "image/gif",
  ...ATTACHMENT_IMAGE_CONTENT_TYPES,
  ...ATTACHMENT_VIDEO_CONTENT_TYPES,
];

function isAllowedContentType(
  candidate: string,
): candidate is AttachmentContentType {
  return (ALLOWED_CONTENT_TYPES as readonly string[]).includes(candidate);
}

/** Растровые форматы, которые имеет смысл конвертировать в AVIF (не gif). */
const CONVERTIBLE_RASTER_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/webp",
]);

export function isVideoContentType(
  candidate: string,
): candidate is "video/mp4" | "video/webm" {
  return (ATTACHMENT_VIDEO_CONTENT_TYPES as readonly string[]).includes(
    candidate,
  );
}

/**
 * Клиентская конвертация растрового изображения (jpeg/png/webp) в AVIF:
 * createImageBitmap → OffscreenCanvas/canvas → toBlob("image/avif", 0.82).
 *
 * Возвращает новый File с типом image/avif или `null`, если конвертация
 * недоступна/не удалась/не оправдала себя (браузер не умеет кодировать AVIF —
 * toBlob вернёт null или подменит тип, например на image/png; либо результат
 * вышел крупнее оригинала). Во всех fallback-случаях вызывающий код отправляет
 * оригинал как есть.
 */
export async function convertImageToAvif(file: File): Promise<File | null> {
  if (!CONVERTIBLE_RASTER_TYPES.has(file.type)) {
    return null;
  }
  if (typeof globalThis.createImageBitmap !== "function") {
    return null;
  }

  let bitmap: ImageBitmap;
  try {
    bitmap = await globalThis.createImageBitmap(file);
  } catch {
    return null;
  }

  try {
    const blob = await drawToAvifBlob(bitmap);
    if (blob?.type !== "image/avif") {
      return null;
    }
    // Конверсия не имеет смысла, если результат не меньше оригинала.
    if (blob.size >= file.size) {
      return null;
    }
    const dotIndex = file.name.lastIndexOf(".");
    const baseName = dotIndex > 0 ? file.name.slice(0, dotIndex) : file.name;
    return new File([blob], `${baseName}.avif`, { type: "image/avif" });
  } catch {
    return null;
  } finally {
    bitmap.close();
  }
}

/** Качество AVIF-кодирования (по контракту — 0.82). */
const AVIF_QUALITY = 0.82;

async function drawToAvifBlob(bitmap: ImageBitmap): Promise<Blob | null> {
  // Предпочтительный путь — OffscreenCanvas (без DOM).
  if (typeof globalThis.OffscreenCanvas === "function") {
    const canvas = new globalThis.OffscreenCanvas(bitmap.width, bitmap.height);
    const context = canvas.getContext("2d");
    if (context === null) {
      return null;
    }
    context.drawImage(bitmap, 0, 0);
    try {
      return await canvas.convertToBlob({
        type: "image/avif",
        quality: AVIF_QUALITY,
      });
    } catch {
      return null;
    }
  }

  // Fallback — DOM-канвас.
  const canvas = document.createElement("canvas");
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  const context = canvas.getContext("2d");
  if (context === null) {
    return null;
  }
  context.drawImage(bitmap, 0, 0);
  return new Promise<Blob | null>((resolve) => {
    canvas.toBlob(
      (blob) => {
        resolve(blob);
      },
      "image/avif",
      AVIF_QUALITY,
    );
  });
}

function validateAttachmentSize(file: File): void {
  if (isVideoContentType(file.type)) {
    if (file.size > MAX_ATTACHMENT_VIDEO_BYTES) {
      throw new Error(
        `Видео должно быть не больше ${String(MAX_ATTACHMENT_VIDEO_BYTES / (1024 * 1024))} МБ`,
      );
    }
    return;
  }
  if (file.size > MAX_ATTACHMENT_IMAGE_BYTES) {
    throw new Error(
      `Изображение должно быть не больше ${String(MAX_ATTACHMENT_IMAGE_BYTES / (1024 * 1024))} МБ`,
    );
  }
}

/**
 * Presigned flow: POST /api/v1/uploads/presign/ → PUT file на upload_url.
 *
 * PUT идёт БЕЗ Authorization (подпись в URL; лишний Authorization → 403 от Garage)
 * и с Content-Type ровно тем же, что был в presign-запросе.
 *
 * Растровые картинки (jpeg/png/webp) предварительно конвертируются в AVIF
 * (см. convertImageToAvif): это касается и обложки рецепта, и аватарок,
 * и вложений-картинок. GIF и видео уходят как есть.
 */
export async function uploadImage(
  file: File,
  purpose: UploadPurpose,
): Promise<components["schemas"]["PresignUploadOut"]> {
  if (!isAllowedContentType(file.type)) {
    throw new Error(
      `Недопустимый тип файла: ${file.type === "" ? "unknown" : file.type}. Разрешены: ${ALLOWED_CONTENT_TYPES.join(", ")}`,
    );
  }

  const prepared = (await convertImageToAvif(file)) ?? file;
  if (!isAllowedContentType(prepared.type)) {
    throw new Error(`Недопустимый тип файла: ${prepared.type}`);
  }

  const presignBody: Schemas["PresignUploadIn"] = {
    purpose,
    content_type: prepared.type,
    size_bytes: prepared.size,
  };

  const presign = await request<components["schemas"]["PresignUploadOut"]>(
    "/api/v1/uploads/presign/",
    {
      method: "POST",
      body: presignBody,
    },
  );

  const putResponse = await fetch(presign.upload_url, {
    method: "PUT",
    headers: { "Content-Type": prepared.type },
    body: prepared,
  });

  if (!putResponse.ok) {
    throw new Error(
      `Не удалось загрузить файл в хранилище (HTTP ${String(putResponse.status)})`,
    );
  }

  return presign;
}

/** Прогресс загрузки файла вложения в процентах 0..100. */
export type UploadProgressListener = (percent: number) => void;

/**
 * Загрузка вложения рецепта (purpose="recipe_attachment"): presign + PUT.
 * Картинки конвертируются в AVIF (см. uploadImage), видео уходит как есть.
 * `onProgress` получает процент отправки PUT-запроса (через XHR upload.onprogress).
 */
export async function uploadAttachment(
  file: File,
  onProgress?: UploadProgressListener,
): Promise<components["schemas"]["PresignUploadOut"]> {
  if (!isAllowedContentType(file.type)) {
    throw new Error(
      `Недопустимый тип файла: ${file.type === "" ? "unknown" : file.type}. Разрешены: ${ALLOWED_CONTENT_TYPES.join(", ")}`,
    );
  }
  validateAttachmentSize(file);

  const prepared = isVideoContentType(file.type)
    ? file
    : ((await convertImageToAvif(file)) ?? file);
  if (!isAllowedContentType(prepared.type)) {
    throw new Error(`Недопустимый тип файла: ${prepared.type}`);
  }

  const presignBody: Schemas["PresignUploadIn"] = {
    purpose: "recipe_attachment",
    content_type: prepared.type,
    size_bytes: prepared.size,
  };
  const presign = await request<components["schemas"]["PresignUploadOut"]>(
    "/api/v1/uploads/presign/",
    {
      method: "POST",
      body: presignBody,
    },
  );

  await putWithProgress(
    presign.upload_url,
    prepared,
    prepared.type,
    onProgress,
  );
  return presign;
}

/**
 * PUT файла в хранилище через XHR — fetch не даёт событий прогресса отправки.
 * Как и в uploadImage: без Authorization, Content-Type ровно из presign-запроса.
 */
function putWithProgress(
  url: string,
  body: File,
  contentType: string,
  onProgress?: UploadProgressListener,
): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.setRequestHeader("Content-Type", contentType);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress !== undefined) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve();
      } else {
        reject(
          new Error(
            `Не удалось загрузить файл в хранилище (HTTP ${String(xhr.status)})`,
          ),
        );
      }
    };
    xhr.onerror = () => {
      reject(
        new Error("Не удалось загрузить файл в хранилище (сетевая ошибка)"),
      );
    };
    xhr.send(body);
  });
}
