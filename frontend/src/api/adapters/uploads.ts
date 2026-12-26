import { request } from "../client";
import type { components } from "../generated/types";

export type UploadPurpose = "recipe_image" | "avatar";

type AllowedContentType =
  components["schemas"]["PresignUploadIn"]["content_type"];

const ALLOWED_CONTENT_TYPES: readonly AllowedContentType[] = [
  "image/png",
  "image/jpeg",
  "image/webp",
  "image/gif",
];

function isAllowedContentType(
  candidate: string,
): candidate is AllowedContentType {
  return (ALLOWED_CONTENT_TYPES as readonly string[]).includes(candidate);
}

/**
 * Presigned flow: POST /api/v1/uploads/presign/ → PUT file на upload_url.
 *
 * PUT идёт БЕЗ Authorization (подпись в URL; лишний Authorization → 403 от Garage)
 * и с Content-Type ровно тем же, что был в presign-запросе.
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

  const presignBody: components["schemas"]["PresignUploadIn"] = {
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
    throw new Error(
      `Не удалось загрузить файл в хранилище (HTTP ${String(putResponse.status)})`,
    );
  }

  return presign;
}
