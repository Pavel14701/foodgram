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

/** Лимиты вложений по контракту: картинки <= 10MB, видео <= 100MB. */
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

export function isVideoContentType(
  candidate: string,
): candidate is "video/mp4" | "video/webm" {
  return (ATTACHMENT_VIDEO_CONTENT_TYPES as readonly string[]).includes(
    candidate,
  );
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

/** Человекочитаемая причина по HTTP-статусу PUT в хранилище. */
const PUT_ERROR_BY_STATUS: Readonly<Record<number, string>> = {
  403: "ссылка на загрузку истекла или не совпадает тип файла",
  404: "хранилище не нашло путь загрузки",
  413: "файл больше лимита хранилища",
};

function putErrorMessage(status: number): string {
  const reason = PUT_ERROR_BY_STATUS[status] ?? "неизвестная ошибка";
  return `Не удалось загрузить файл в хранилище: ${reason} (HTTP ${String(status)})`;
}

/**
 * Presigned flow: POST /api/v1/uploads/presign/ -> PUT file на upload_url.
 *
 * PUT идёт без Authorization (подпись в URL; лишний Authorization -> 403 от Garage)
 * и с Content-Type ровно тем же, что был в presign-запросе.
 *
 * Файл уходит как есть (исходный File): перекодировка изображений в AVIF
 * выполняется на бэкенде Celery-воркером после загрузки, клиент её не
 * дублирует.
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

  const presignBody: Schemas["PresignUploadIn"] = {
    purpose,
    content_type: file.type,
    size_bytes: file.size,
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
    headers: { "Content-Type": file.type },
    body: file,
  });

  if (!putResponse.ok) {
    throw new Error(putErrorMessage(putResponse.status));
  }

  return presign;
}

/** Прогресс загрузки файла вложения в процентах 0..100. */
export type UploadProgressListener = (percent: number) => void;

/**
 * Загрузка вложения рецепта (purpose="recipe_attachment"): presign + PUT.
 * Файл уходит как есть (перекодировка: на бэкенде, см. uploadImage).
 * `onProgress` получает процент отправки PUT-запроса (через XHR
 * upload.onprogress).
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

  const presignBody: Schemas["PresignUploadIn"] = {
    purpose: "recipe_attachment",
    content_type: file.type,
    size_bytes: file.size,
  };
  const presign = await request<components["schemas"]["PresignUploadOut"]>(
    "/api/v1/uploads/presign/",
    {
      method: "POST",
      body: presignBody,
    },
  );

  await putWithProgress(presign.upload_url, file, file.type, onProgress);
  return presign;
}

/**
 * PUT файла в хранилище через XHR: fetch не даёт событий прогресса отправки.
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
        reject(new Error(putErrorMessage(xhr.status)));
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
