import { api } from "../../api";
import {
  MAX_ATTACHMENT_IMAGE_BYTES,
  MAX_ATTACHMENT_VIDEO_BYTES,
} from "../../api";
import { getErrorMessage } from "../../configs/errors";
import {
  createGalleryBlockDraft,
  createImageBlockDraft,
  createTextBlockDraft,
  createVideoBlockDraft,
  moveRecipeBlock,
  removeRecipeBlock,
} from "../../utils/recipe-blocks";
import type {
  GalleryImageDraft,
  RecipeBlockDraft,
} from "../../utils/recipe-blocks";
import { IMAGE_ACCEPT, VIDEO_ACCEPT } from "./shared";
import { useState } from "react";
import type { ChangeEvent, Dispatch, RefObject, SetStateAction } from "react";

/** Продуктовый лимит: максимум строк ошибок под тайлами галереи. */
const MAX_GALLERY_ERROR_LINES = 3;

/** Строка видимой ошибки загрузки фото галереи (с ключом для React). */
export interface GalleryErrorLine {
  entryKey: string;
  text: string;
}

/**
 * Строки ошибок упавших фото галереи: до MAX_GALLERY_ERROR_LINES
 * строк "{title}: {errorMessage}", дальше одна свёртка "и ещё N".
 */
export function galleryErrorLines(
  entries: readonly GalleryImageDraft[],
): GalleryErrorLine[] {
  const failed = entries.filter(
    (entry) => entry.status === "error" && entry.errorMessage !== "",
  );
  const lines = failed.slice(0, MAX_GALLERY_ERROR_LINES).map((entry) => ({
    entryKey: entry.localId,
    text: `${entry.title}: ${entry.errorMessage}`,
  }));
  const restCount = failed.length - lines.length;
  if (restCount > 0) {
    lines.push({ entryKey: "rest", text: `и ещё ${String(restCount)}` });
  }
  return lines;
}

/** Новый пустой блок ("пустышка") по виду кнопки добавления. */
function newBlockDraft(
  kind: "text" | "image" | "video" | "gallery",
): RecipeBlockDraft {
  switch (kind) {
    case "text":
      return createTextBlockDraft();
    case "image":
      return createImageBlockDraft();
    case "video":
      return createVideoBlockDraft();
    case "gallery":
      return createGalleryBlockDraft();
  }
}

interface UseBlocksOptions {
  /** Любое изменение полей гасит подсказку валидации. */
  onInteraction: () => void;
  /** object URL превью: реестр для освобождения при размонтировании. */
  createdPreviewUrlsRef: RefObject<Set<string>>;
}

export interface UseBlocksResult {
  blocks: RecipeBlockDraft[];
  setBlocks: Dispatch<SetStateAction<RecipeBlockDraft[]>>;
  blocksError: string;
  patchBlock: (blockLocalId: string, patch: Partial<RecipeBlockDraft>) => void;
  handleAddBlock: (kind: "text" | "image" | "video" | "gallery") => void;
  handleMoveBlock: (blockLocalId: string, direction: "up" | "down") => void;
  handleRemoveBlock: (blockLocalId: string) => void;
  handleBlockFileChange: (
    blockLocalId: string,
    isVideo: boolean,
    event: ChangeEvent<HTMLInputElement>,
  ) => void;
  handleGalleryFilesChange: (
    blockLocalId: string,
    event: ChangeEvent<HTMLInputElement>,
  ) => void;
  handleRemoveGalleryEntry: (
    blockLocalId: string,
    entryLocalId: string,
  ) => void;
}

export function useBlocks({
  onInteraction,
  createdPreviewUrlsRef,
}: UseBlocksOptions): UseBlocksResult {
  // Блоковый редактор (текст / фото / видео / видео-ссылка / галерея)
  const [blocks, setBlocks] = useState<RecipeBlockDraft[]>([]);
  const [blocksError, setBlocksError] = useState("");

  const patchBlock = (
    blockLocalId: string,
    patch: Partial<RecipeBlockDraft>,
  ): void => {
    onInteraction();
    setBlocks((prevBlocks) =>
      prevBlocks.map((block): RecipeBlockDraft =>
        block.localId === blockLocalId
          ? ({ ...block, ...patch } as RecipeBlockDraft)
          : block,
      ),
    );
  };

  const patchGalleryEntry = (
    blockLocalId: string,
    entryLocalId: string,
    patch: Partial<GalleryImageDraft>,
  ): void => {
    onInteraction();
    setBlocks((prevBlocks) =>
      prevBlocks.map((block) => {
        if (block.kind !== "gallery" || block.localId !== blockLocalId) {
          return block;
        }
        return {
          ...block,
          entries: block.entries.map((entry) =>
            entry.localId === entryLocalId ? { ...entry, ...patch } : entry,
          ),
        };
      }),
    );
  };

  const handleAddBlock = (
    kind: "text" | "image" | "video" | "gallery",
  ): void => {
    setBlocksError("");
    onInteraction();
    setBlocks((prevBlocks) => [...prevBlocks, newBlockDraft(kind)]);
  };

  const handleMoveBlock = (
    blockLocalId: string,
    direction: "up" | "down",
  ): void => {
    onInteraction();
    setBlocks((prevBlocks) =>
      moveRecipeBlock(prevBlocks, blockLocalId, direction),
    );
  };

  const handleRemoveBlock = (blockLocalId: string): void => {
    onInteraction();
    setBlocks((prevBlocks) => removeRecipeBlock(prevBlocks, blockLocalId));
  };

  const startBlockUpload = (blockLocalId: string, file: File): void => {
    void api.uploads
      .uploadAttachment(file, (percent) => {
        patchBlock(blockLocalId, { progress: percent });
      })
      .then((presign) => {
        patchBlock(blockLocalId, {
          status: "done",
          progress: 100,
          uploadKey: presign.object_key,
          errorMessage: "",
        });
      })
      .catch((error: unknown) => {
        patchBlock(blockLocalId, {
          status: "error",
          errorMessage: getErrorMessage(error),
        });
      });
  };

  const validateBlockFile = (file: File, isVideo: boolean): string | null => {
    const allowed = isVideo ? VIDEO_ACCEPT : IMAGE_ACCEPT;
    if (!allowed.includes(file.type)) {
      return `Файл «${file.name}»: поддерживаются ${allowed.join(", ")}`;
    }
    const maxBytes = isVideo
      ? MAX_ATTACHMENT_VIDEO_BYTES
      : MAX_ATTACHMENT_IMAGE_BYTES;
    if (file.size > maxBytes) {
      return `Файл «${file.name}»: не больше ${String(Math.round(maxBytes / (1024 * 1024)))} МБ`;
    }
    return null;
  };

  /** Выбор файла для фото- или видео-блока (видео: source="file"). */
  const handleBlockFileChange = (
    blockLocalId: string,
    isVideo: boolean,
    event: ChangeEvent<HTMLInputElement>,
  ): void => {
    const file = event.target.files?.[0] ?? null;
    event.target.value = "";
    if (file === null) {
      return;
    }
    const validationMessage = validateBlockFile(file, isVideo);
    if (validationMessage !== null) {
      setBlocksError(validationMessage);
      return;
    }
    setBlocksError("");
    const previewUrl = isVideo ? null : URL.createObjectURL(file);
    if (previewUrl !== null) {
      createdPreviewUrlsRef.current.add(previewUrl);
    }
    patchBlock(blockLocalId, {
      file,
      title: file.name,
      previewUrl,
      status: "uploading",
      progress: 0,
      errorMessage: "",
      uploadKey: null,
    });
    startBlockUpload(blockLocalId, file);
  };

  /** Мультивыбор файлов в галерею; загрузка стартует сразу. */
  const handleGalleryFilesChange = (
    blockLocalId: string,
    event: ChangeEvent<HTMLInputElement>,
  ): void => {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (files.length === 0) {
      return;
    }
    setBlocksError("");
    onInteraction();
    const prepared: { draft: GalleryImageDraft; file: File }[] = [];
    for (const file of files) {
      const validationMessage = validateBlockFile(file, false);
      if (validationMessage !== null) {
        setBlocksError(validationMessage);
        continue;
      }
      const previewUrl = URL.createObjectURL(file);
      createdPreviewUrlsRef.current.add(previewUrl);
      prepared.push({
        file,
        draft: {
          localId: crypto.randomUUID(),
          file,
          uploadKey: null,
          previewUrl,
          title: file.name,
          status: "uploading",
          progress: 0,
          errorMessage: "",
        },
      });
    }
    if (prepared.length === 0) {
      return;
    }
    setBlocks((prevBlocks) =>
      prevBlocks.map((block) =>
        block.kind === "gallery" && block.localId === blockLocalId
          ? {
              ...block,
              entries: [
                ...block.entries,
                ...prepared.map((entry) => entry.draft),
              ],
            }
          : block,
      ),
    );
    for (const entry of prepared) {
      const entryLocalId = entry.draft.localId;
      void api.uploads
        .uploadAttachment(entry.file, (percent) => {
          patchGalleryEntry(blockLocalId, entryLocalId, { progress: percent });
        })
        .then((presign) => {
          patchGalleryEntry(blockLocalId, entryLocalId, {
            status: "done",
            progress: 100,
            uploadKey: presign.object_key,
            errorMessage: "",
          });
        })
        .catch((error: unknown) => {
          patchGalleryEntry(blockLocalId, entryLocalId, {
            status: "error",
            errorMessage: getErrorMessage(error),
          });
        });
    }
  };

  const handleRemoveGalleryEntry = (
    blockLocalId: string,
    entryLocalId: string,
  ): void => {
    onInteraction();
    setBlocks((prevBlocks) =>
      prevBlocks.map((block) => {
        if (block.kind !== "gallery" || block.localId !== blockLocalId) {
          return block;
        }
        return {
          ...block,
          entries: block.entries.filter(
            (entry) => entry.localId !== entryLocalId,
          ),
        };
      }),
    );
  };

  return {
    blocks,
    setBlocks,
    blocksError,
    patchBlock,
    handleAddBlock,
    handleMoveBlock,
    handleRemoveBlock,
    handleBlockFileChange,
    handleGalleryFilesChange,
    handleRemoveGalleryEntry,
  };
}
