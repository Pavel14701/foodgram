import { useMutation } from "@tanstack/react-query";
import { useContext, useEffect, useRef, useState } from "react";
import type {
  ChangeEvent,
  KeyboardEvent,
  ReactElement,
  RefObject,
  SyntheticEvent,
} from "react";
import { useNavigate } from "react-router";
import cn from "classnames";
import { api } from "../../api";
import {
  ATTACHMENT_IMAGE_CONTENT_TYPES,
  ATTACHMENT_VIDEO_CONTENT_TYPES,
  MAX_ATTACHMENT_IMAGE_BYTES,
  MAX_ATTACHMENT_VIDEO_BYTES,
} from "../../api";
import type { components } from "../../api/generated/types";
import { getErrorMessage, getRecipeErrorMessage } from "../../configs/errors";
import { applyRecipeUpdate, queryKeys } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import {
  buildIngredientsPayload,
  formatIngredientVariants,
  mergeAsAlternatives,
  pruneSoloGroups,
  ungroupAlternatives,
} from "../../utils/ingredients";
import type { IngredientDraft } from "../../utils/ingredients";
import {
  GALLERY_LAYOUT_LABELS,
  GALLERY_LAYOUT_OPTIONS,
  GALLERY_LAYOUT_TITLES,
  IMAGE_LAYOUT_LABELS,
  IMAGE_LAYOUT_OPTIONS,
  IMAGE_LAYOUT_TITLES,
  blockIncompleteMessage,
  blockViewsFromDrafts,
  blocksDraftsFromRecipe,
  buildRecipeBlocksPayload,
  createGalleryBlockDraft,
  createImageBlockDraft,
  createTextBlockDraft,
  createVideoBlockDraft,
  findFirstIncompleteBlock,
  isHttpsUrl,
  isBlockFailed,
  isBlockUploading,
  moveRecipeBlock,
  removeRecipeBlock,
} from "../../utils/recipe-blocks";
import type {
  GalleryImageDraft,
  RecipeBlockDraft,
} from "../../utils/recipe-blocks";
import { Button } from "../button";
import { Container } from "../container";
import { FileInput } from "../file-input";
import { Form } from "../form";
import { Icons } from "../icons";
import { IngredientsSearch } from "../ingredients-search";
import { Input } from "../input";
import { Main } from "../main";
import { RecipeTextEditor } from "../recipe-text-editor";
import { Title } from "../title";
import { UserContext } from "../../contexts";
import { SingleCardView } from "../../pages/single-card/single-card-view";
import styles from "../../pages/recipe.module.scss";

type TagOut = components["schemas"]["TagOut"];
type IngredientOut = components["schemas"]["IngredientOut"];

export type RecipeFormMode = "create" | "edit";

interface TagWithValue extends TagOut {
  value: boolean;
}

interface IngredientValue {
  name: string;
  id: number | null;
  amount: string;
  measurement_unit: string;
}

const emptyIngredientValue: IngredientValue = {
  name: "",
  id: null,
  amount: "",
  measurement_unit: "",
};

const FORM_TITLES: Record<RecipeFormMode, string> = {
  create: "Создание рецепта",
  edit: "Редактирование рецепта",
};

/** Продуктовый лимит: максимум тегов на одном рецепте. */
export const MAX_RECIPE_TAGS = 10;

/** Допустимые типы файлов для фото/галереи и видео (по контракту presign). */
const IMAGE_ACCEPT: readonly string[] = ATTACHMENT_IMAGE_CONTENT_TYPES;
const VIDEO_ACCEPT: readonly string[] = ATTACHMENT_VIDEO_CONTENT_TYPES;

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

/** Продуктовый лимит: максимум строк ошибок под тайлами галереи. */
const MAX_GALLERY_ERROR_LINES = 3;

/** Строка видимой ошибки загрузки фото галереи (с ключом для React). */
interface GalleryErrorLine {
  entryKey: string;
  text: string;
}

/**
 * Строки ошибок упавших фото галереи: до MAX_GALLERY_ERROR_LINES
 * строк "{title}: {errorMessage}", дальше одна свёртка "и ещё N".
 */
function galleryErrorLines(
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

export interface RecipeFormProps {
  mode: RecipeFormMode;
  /** id рецепта; обязателен для mode="edit". */
  recipeId?: number | undefined;
  onItemDelete?: (() => void) | undefined;
}

export function RecipeForm({
  mode,
  recipeId,
  onItemDelete,
}: RecipeFormProps): ReactElement {
  const isEdit = mode === "edit";
  const formTitle = FORM_TITLES[mode];

  const [tags, setTags] = useState<TagWithValue[]>([]);
  const [recipeName, setRecipeName] = useState("");
  const navigate = useNavigate();
  const [ingredientValue, setIngredientValue] = useState<IngredientValue>(
    emptyIngredientValue,
  );
  const [recipeIngredients, setRecipeIngredients] = useState<
    IngredientDraft[]
  >([]);
  const [recipeTime, setRecipeTime] = useState("");
  const [recipeFile, setRecipeFile] = useState<File | string | null>(null);

  const [ingredients, setIngredients] = useState<IngredientOut[]>([]);
  const [showIngredients, setShowIngredients] = useState(false);
  const [loading, setLoading] = useState(isEdit);
  const [submitError, setSubmitError] = useState({ submitError: "" });
  const [ingredientError, setIngredientError] = useState("");

  // Кастомные ингредиенты (инлайн-создание)
  const [isCreatingIngredient, setIsCreatingIngredient] = useState(false);
  const [newIngredientUnit, setNewIngredientUnit] = useState("");

  // Вариации ингредиентов ("или то, или то")
  const [ingredientSelection, setIngredientSelection] = useState<number[]>([]);

  // Блоковый редактор (текст / фото / видео / видео-ссылка / галерея)
  const [blocks, setBlocks] = useState<RecipeBlockDraft[]>([]);
  const [blocksError, setBlocksError] = useState("");
  const [previewOpen, setPreviewOpen] = useState(false);

  // Валидация: скролл к незаполненному месту + акцентная подсветка на 2 с;
  // текст подсказки живёт у якоря, пока пользователь не изменит поле/блок.
  const [highlightAnchor, setHighlightAnchor] = useState<string | null>(null);
  const [validationHint, setValidationHint] = useState<{
    anchor: string;
    message: string;
  } | null>(null);
  const nameAnchorRef = useRef<HTMLDivElement | null>(null);
  const tagsAnchorRef = useRef<HTMLDivElement | null>(null);
  const ingredientsAnchorRef = useRef<HTMLDivElement | null>(null);
  const timeAnchorRef = useRef<HTMLDivElement | null>(null);
  const coverAnchorRef = useRef<HTMLDivElement | null>(null);
  const blocksAnchorRef = useRef<HTMLDivElement | null>(null);
  const blockAnchorsRef = useRef<Map<string, HTMLDivElement>>(new Map());
  const highlightTimerRef = useRef<number | null>(null);

  // Превью обложки для модалки предпросмотра
  const [coverPreviewUrl, setCoverPreviewUrl] = useState<string | null>(null);
  const createdPreviewUrlsRef = useRef<Set<string>>(new Set());

  // Поиск тегов (чипсы-пресеты убраны) + лимит MAX_RECIPE_TAGS
  const [tagSearch, setTagSearch] = useState("");
  const [showTagOptions, setShowTagOptions] = useState(false);
  const [tagError, setTagError] = useState("");
  const [duplicateTagId, setDuplicateTagId] = useState<number | null>(null);
  const duplicateTagTimerRef = useRef<number | null>(null);

  const visibleIngredients = ingredientValue.name === "" ? [] : ingredients;

  /** Единицы измерения, известные из результатов поиска: для datalist. */
  const knownUnits = Array.from(
    new Set(
      ingredients
        .map((ingredient) => ingredient.measurement_unit)
        .filter((unit) => unit !== ""),
    ),
  );

  // -- Теги: поиск/лимит/дубли (производные) --

  const selectedTagsCount = tags.filter((tag) => tag.value).length;
  const tagsAtLimit = selectedTagsCount >= MAX_RECIPE_TAGS;
  const selectedTagChips = tags.filter((tag) => tag.value);
  const tagQuery = tagSearch.trim().toLowerCase();
  const matchingTags = tags.filter(
    (tag) =>
      !tag.value &&
      tagQuery !== "" &&
      tag.name.toLowerCase().includes(tagQuery),
  );
  const exactSelectedTag = tags.find(
    (tag) => tag.value && tag.name.toLowerCase() === tagQuery,
  );
  const exactUnselectedTag = tags.find(
    (tag) => !tag.value && tag.name.toLowerCase() === tagQuery,
  );
  const canOfferNewTag =
    tagQuery !== "" &&
    !tagsAtLimit &&
    exactSelectedTag === undefined &&
    exactUnselectedTag === undefined;
  const showTagDropdown =
    showTagOptions &&
    !tagsAtLimit &&
    (matchingTags.length > 0 || canOfferNewTag);

  const handleAddIngredient = (): string | undefined => {
    const amount = ingredientValue.amount;
    if (isEdit && amount !== "" && !/^\d+$/.test(amount)) {
      return "Количество ингредиента должно быть целым числом";
    }

    if (
      amount === "" ||
      ingredientValue.name === "" ||
      ingredientValue.id === null
    ) {
      return "Ингредиент не выбран";
    }

    if (
      recipeIngredients.find(({ name }) => name === ingredientValue.name) !==
      undefined
    ) {
      return "Ингредиент уже выбран";
    }

    setRecipeIngredients([
      ...recipeIngredients,
      {
        id: ingredientValue.id,
        name: ingredientValue.name,
        amount,
        measurement_unit: ingredientValue.measurement_unit,
      },
    ]);
    setIngredientValue(emptyIngredientValue);
    return undefined;
  };

  useEffect(() => {
    if (ingredientValue.name === "") {
      return;
    }
    let cancelled = false;
    void api.ingredients
      .searchIngredients({ name: ingredientValue.name })
      .then((response) => {
        if (cancelled) {
          return;
        }
        setIngredients(response.page.object_list);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [ingredientValue.name]);

  useEffect(() => {
    let cancelled = false;
    void api.tags
      .listTags()
      .then((tagsList) => {
        if (cancelled) {
          return;
        }
        // новые рецепты стартуют без выбранных тегов; в edit значения
        // выставляет префилл из recipe.tags
        setTags(tagsList.map((tag) => ({ ...tag, value: false })));
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!isEdit || tags.length === 0 || !loading || recipeId === undefined) {
      return;
    }
    let cancelled = false;
    void api.recipes
      .getRecipe(recipeId)
      .then((response) => {
        if (cancelled) {
          return;
        }
        const {
          image,
          tags: recipeTags,
          cooking_time,
          name,
          ingredients: fetchedIngredients,
          blocks: recipeBlocks,
        } = response;
        setRecipeName(name);
        setRecipeTime(String(cooking_time));
        setRecipeFile(image);
        // Вариации разворачиваем в плоский список: участники одной группы
        // получают общую uuid-строку, чтобы редактировать их поштучно.
        const drafts: IngredientDraft[] = [];
        for (const ingredient of fetchedIngredients) {
          // по контракту alternatives приходит всегда ([] у обычных позиций)
          const alternatives = ingredient.alternatives;
          if (alternatives.length === 0) {
            drafts.push({
              id: ingredient.id,
              name: ingredient.name,
              amount: ingredient.amount,
              measurement_unit: ingredient.measurement_unit,
            });
            continue;
          }
          const group = crypto.randomUUID();
          drafts.push({
            id: ingredient.id,
            name: ingredient.name,
            amount: ingredient.amount,
            measurement_unit: ingredient.measurement_unit,
            group,
          });
          for (const alternative of alternatives) {
            drafts.push({
              id: alternative.id,
              name: alternative.name,
              amount: alternative.amount,
              measurement_unit: alternative.measurement_unit,
              group,
            });
          }
        }
        setRecipeIngredients(drafts);
        // Prefill блокового редактора из blocks детального ответа.
        setBlocks(blocksDraftsFromRecipe(recipeBlocks));
        setTags((prevTags) =>
          prevTags.map((entry) => ({
            ...entry,
            value: recipeTags.some((tag) => tag.id === entry.id),
          })),
        );
        setLoading(false);
      })
      .catch(() => {
        if (!cancelled) {
          void navigate("/recipes");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [isEdit, tags, loading, recipeId, navigate]);

  // Освобождаем object URL превью при размонтировании формы.
  useEffect(() => {
    const createdUrls = createdPreviewUrlsRef.current;
    return () => {
      for (const previewUrl of createdUrls) {
        URL.revokeObjectURL(previewUrl);
      }
      createdUrls.clear();
    };
  }, []);

  // Закрытие предпросмотра по Escape.
  useEffect(() => {
    if (!previewOpen) {
      return;
    }
    const handleKeyDown = (event: globalThis.KeyboardEvent): void => {
      if (event.key === "Escape") {
        setPreviewOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [previewOpen]);

  const handleTagsChange = (tagId: number | string): void => {
    clearValidationFeedback();
    setTags((prevTags) =>
      prevTags.map((tag) =>
        tag.id === tagId ? { ...tag, value: !tag.value } : tag,
      ),
    );
  };

  const handleIngredientAutofill = ({
    id,
    name,
    measurement_unit,
  }: IngredientOut): void => {
    setIngredientValue((prevValue) => ({
      ...prevValue,
      id,
      name,
      measurement_unit,
    }));
  };

  // -- Кастомный ингредиент --

  /** Введённое имя есть среди найденных (без учёта регистра)? */
  const hasExactIngredientMatch =
    ingredientValue.name.trim() !== "" &&
    ingredients.some(
      (ingredient) =>
        ingredient.name.trim().toLowerCase() ===
        ingredientValue.name.trim().toLowerCase(),
    );
  const canCreateIngredient =
    ingredientValue.name.trim() !== "" &&
    ingredientValue.id === null &&
    !hasExactIngredientMatch;

  const createIngredientMutation = useMutation({
    mutationFn: (input: { name: string; measurement_unit: string }) =>
      api.ingredients.createIngredient(input),
    onSuccess: (created) => {
      // Сразу подставляем созданный ингредиент в селект рецепта.
      setIngredientValue((prevValue) => ({
        ...prevValue,
        id: created.id,
        name: created.name,
        measurement_unit: created.measurement_unit,
      }));
      setIsCreatingIngredient(false);
      setNewIngredientUnit("");
      setIngredients([]);
      setShowIngredients(false);
      setIngredientError("");
    },
    onError: (error: unknown) => {
      setIngredientError(getErrorMessage(error));
    },
  });

  const handleCreateIngredient = (): void => {
    const name = ingredientValue.name.trim();
    const unit = newIngredientUnit.trim();
    if (name === "") {
      setIngredientError("Введите название ингредиента");
      return;
    }
    if (unit === "") {
      setIngredientError("Укажите единицу измерения");
      return;
    }
    createIngredientMutation.mutate({ name, measurement_unit: unit });
  };

  // -- Поиск тегов --

  const createTagMutation = useMutation({
    mutationFn: (name: string) => api.tags.createTag({ name }),
    onSuccess: (created) => {
      setTags((prevTags) => {
        const existing = prevTags.find((tag) => tag.id === created.id);
        if (existing !== undefined) {
          // 200: тег уже существовал: просто выбираем его.
          return prevTags.map((tag) =>
            tag.id === created.id ? { ...tag, value: true } : tag,
          );
        }
        return [...prevTags, { ...created, value: true }];
      });
      setTagSearch("");
      setShowTagOptions(false);
      setTagError("");
    },
    onError: (error: unknown) => {
      setTagError(getErrorMessage(error));
    },
  });

  /** Подсветка выбранного чипа при попытке добавить дубликат. */
  const highlightDuplicateTag = (tagId: number): void => {
    setDuplicateTagId(tagId);
    if (duplicateTagTimerRef.current !== null) {
      clearTimeout(duplicateTagTimerRef.current);
    }
    duplicateTagTimerRef.current = window.setTimeout(() => {
      duplicateTagTimerRef.current = null;
      setDuplicateTagId(null);
    }, 1500);
  };

  /**
   * "Добавить" из поиска: выбранный дубль -> подсветка чипа; существующий
   * невыбранный -> просто выбрать; иначе get-or-create через API.
   */
  const addTagFromSearch = (): void => {
    const name = tagSearch.trim();
    if (name === "") {
      setTagError("Введите название тега");
      return;
    }
    if (tagsAtLimit) {
      setTagError(`Максимум ${String(MAX_RECIPE_TAGS)} тегов`);
      return;
    }
    const lowerName = name.toLowerCase();
    const selectedDuplicate = tags.find(
      (tag) => tag.value && tag.name.toLowerCase() === lowerName,
    );
    if (selectedDuplicate !== undefined) {
      highlightDuplicateTag(selectedDuplicate.id);
      setTagSearch("");
      setTagError("");
      return;
    }
    const existingUnselected = tags.find(
      (tag) => !tag.value && tag.name.toLowerCase() === lowerName,
    );
    if (existingUnselected !== undefined) {
      handleTagsChange(existingUnselected.id);
      setTagSearch("");
      setShowTagOptions(false);
      setTagError("");
      return;
    }
    createTagMutation.mutate(name);
  };

  /** Снятие выбранного тега крестиком на чипе. */
  const handleRemoveTag = (tagId: number): void => {
    clearValidationFeedback();
    handleTagsChange(tagId);
  };

  // -- Блоковый редактор --

  const patchBlock = (
    blockLocalId: string,
    patch: Partial<RecipeBlockDraft>,
  ): void => {
    clearValidationFeedback();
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
    clearValidationFeedback();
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
    clearValidationFeedback();
    setBlocks((prevBlocks) => [...prevBlocks, newBlockDraft(kind)]);
  };

  const handleMoveBlock = (
    blockLocalId: string,
    direction: "up" | "down",
  ): void => {
    clearValidationFeedback();
    setBlocks((prevBlocks) =>
      moveRecipeBlock(prevBlocks, blockLocalId, direction),
    );
  };

  const handleRemoveBlock = (blockLocalId: string): void => {
    clearValidationFeedback();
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
    clearValidationFeedback();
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
    clearValidationFeedback();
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

  // -- Вариации ("или то, или то") --

  const toggleIngredientSelection = (ingredientId: number): void => {
    setIngredientSelection((prevSelection) =>
      prevSelection.includes(ingredientId)
        ? prevSelection.filter((id) => id !== ingredientId)
        : [...prevSelection, ingredientId],
    );
  };

  const handleMergeAlternatives = (): void => {
    setRecipeIngredients((prevIngredients) =>
      mergeAsAlternatives(prevIngredients, ingredientSelection),
    );
    setIngredientSelection([]);
  };

  const handleUngroupAlternatives = (ingredientId: number): void => {
    setRecipeIngredients((prevIngredients) => {
      const target = prevIngredients.find(
        (draft) => draft.id === ingredientId,
      );
      if (target?.group === undefined) {
        return prevIngredients;
      }
      const groupMemberIds = prevIngredients
        .filter((draft) => draft.group === target.group)
        .map((draft) => draft.id);
      return pruneSoloGroups(
        ungroupAlternatives(prevIngredients, groupMemberIds),
      );
    });
  };

  const handleRemoveIngredient = (ingredientId: number): void => {
    setRecipeIngredients((prevIngredients) =>
      pruneSoloGroups(
        prevIngredients.filter((draft) => draft.id !== ingredientId),
      ),
    );
    setIngredientSelection((prevSelection) =>
      prevSelection.filter((id) => id !== ingredientId),
    );
  };

  /** Группы вариаций для подписи "X или Y". */
  const variationGroups = (): IngredientDraft[][] => {
    const buckets = new Map<string, IngredientDraft[]>();
    for (const draft of recipeIngredients) {
      if (draft.group === undefined) continue;
      const bucket = buckets.get(draft.group) ?? [];
      bucket.push(draft);
      buckets.set(draft.group, bucket);
    }
    return Array.from(buckets.values());
  };

  // -- Валидация и публикация --

  interface FormValidation {
    message: string;
    /** Ключ места в форме: поле ("name", "tags", ...) или `block:{localId}`. */
    anchor: string;
  }

  const blockAnchorKey = (localId: string): string => `block:${localId}`;

  const anchorElement = (anchor: string): HTMLElement | null => {
    if (anchor.startsWith("block:")) {
      return (
        blockAnchorsRef.current.get(anchor.slice("block:".length)) ?? null
      );
    }
    const fieldAnchors: Record<string, RefObject<HTMLDivElement | null>> = {
      name: nameAnchorRef,
      tags: tagsAnchorRef,
      ingredients: ingredientsAnchorRef,
      time: timeAnchorRef,
      cover: coverAnchorRef,
      blocks: blocksAnchorRef,
    };
    return fieldAnchors[anchor]?.current ?? null;
  };

  /** Гасит подсказку и подсветку (при изменении полей/блоков и новой попытке). */
  const clearValidationFeedback = (): void => {
    if (highlightTimerRef.current !== null) {
      clearTimeout(highlightTimerRef.current);
      highlightTimerRef.current = null;
    }
    setHighlightAnchor(null);
    setValidationHint((prev) => (prev === null ? prev : null));
    if (submitError.submitError !== "") {
      setSubmitError({ submitError: "" });
    }
  };

  /**
   * Показывает подсказку у первого незаполненного места, скроллит к нему
   * и подсвечивает на 2 с. Подсказка (в отличие от подсветки) не гаснет
   * по таймеру: только при изменении поля/блока (clearValidationFeedback).
   */
  const showValidationFeedback = (validation: FormValidation): void => {
    setValidationHint({
      anchor: validation.anchor,
      message: validation.message,
    });
    setHighlightAnchor(validation.anchor);
    if (highlightTimerRef.current !== null) {
      clearTimeout(highlightTimerRef.current);
    }
    highlightTimerRef.current = window.setTimeout(() => {
      highlightTimerRef.current = null;
      setHighlightAnchor(null);
    }, 2000);
    anchorElement(validation.anchor)?.scrollIntoView({
      behavior: "smooth",
      block: "center",
    });
  };

  // Гасим подсветку при размонтировании формы.
  useEffect(() => {
    const timerRef = highlightTimerRef;
    const duplicateTimerRef = duplicateTagTimerRef;
    return () => {
      if (timerRef.current !== null) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      if (duplicateTimerRef.current !== null) {
        clearTimeout(duplicateTimerRef.current);
        duplicateTimerRef.current = null;
      }
    };
  }, []);

  /**
   * Полная валидация перед публикацией: поля формы + блоки
   * ("пустышки": пустой текст, файл не выбран/не залит: блокировать).
   */
  const validateForm = (): FormValidation | null => {
    if (recipeName.trim() === "") {
      return { message: "Укажите название", anchor: "name" };
    }
    if (tags.filter((tag) => tag.value).length === 0) {
      return { message: "Выберите хотя бы один тег", anchor: "tags" };
    }
    if (recipeIngredients.length === 0) {
      return {
        message: "Добавьте минимум один ингредиент",
        anchor: "ingredients",
      };
    }
    if (recipeTime.trim() === "") {
      return { message: "Укажите время приготовления", anchor: "time" };
    }
    if (recipeFile === "" || recipeFile === null) {
      return { message: "Добавьте обложку", anchor: "cover" };
    }
    if (blocks.length === 0) {
      return { message: "Добавьте блок контента", anchor: "blocks" };
    }
    const uploading = blocks.find(isBlockUploading);
    if (uploading !== undefined) {
      return {
        message: "Дождитесь загрузки файлов в блоках",
        anchor: blockAnchorKey(uploading.localId),
      };
    }
    const failed = blocks.find(isBlockFailed);
    if (failed !== undefined) {
      return {
        message:
          "Удалите файл, который не удалось загрузить, или загрузите его заново",
        anchor: blockAnchorKey(failed.localId),
      };
    }
    const incomplete = findFirstIncompleteBlock(blocks);
    if (incomplete !== null) {
      const position = blocks.findIndex(
        (block) => block.localId === incomplete.localId,
      );
      return {
        message: blockIncompleteMessage(incomplete, position),
        anchor: blockAnchorKey(incomplete.localId),
      };
    }
    return null;
  };

  const submitMutation = useMutation({
    mutationFn: (): Promise<void> => {
      const blocksPayload = buildRecipeBlocksPayload(blocks);
      if (blocksPayload === null) {
        return Promise.reject(new Error("Блоки контента не заполнены"));
      }
      const payload = {
        name: recipeName,
        ingredients: buildIngredientsPayload(recipeIngredients),
        tags: tags.filter((tag) => tag.value).map((tag) => tag.slug),
        cooking_time: Number(recipeTime),
      };
      if (isEdit && recipeId !== undefined) {
        return api.recipes
          .updateRecipe(recipeId, {
            ...payload,
            blocks: blocksPayload,
            ...(recipeFile instanceof File ? { file: recipeFile } : {}),
          })
          .then((updated) => {
            applyRecipeUpdate(queryClient, updated);
            void navigate(`/recipes/${String(recipeId)}`);
          });
      }
      if (!(recipeFile instanceof File)) {
        return Promise.reject(new Error("Файл рецепта не выбран"));
      }
      return api.recipes
        .createRecipe({
          ...payload,
          blocks: blocksPayload,
          file: recipeFile,
        })
        .then((created) => {
          queryClient.setQueryData(queryKeys.recipe(created.id), created);
          void queryClient.invalidateQueries({ queryKey: ["recipes"] });
          void navigate(`/recipes/${String(created.id)}`);
        });
    },
    onSuccess: () => {
      setSubmitError({ submitError: "" });
    },
    onError: (error: unknown) => {
      setSubmitError({ submitError: getRecipeErrorMessage(error) });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (): Promise<void> => {
      if (recipeId === undefined) {
        return Promise.reject(new Error("recipeId отсутствует"));
      }
      return api.recipes.deleteRecipe(recipeId);
    },
    onSuccess: () => {
      queryClient.removeQueries({
        queryKey: queryKeys.recipe(recipeId ?? 0),
      });
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
      onItemDelete?.();
      void navigate("/recipes");
    },
    onError: (error: unknown) => {
      setSubmitError({ submitError: getRecipeErrorMessage(error) });
    },
  });

  /** Единая точка публикации: валидация -> мутация. */
  const runSubmit = (): void => {
    const validation = validateForm();
    if (validation !== null) {
      showValidationFeedback(validation);
      return;
    }
    submitMutation.mutate();
  };

  const handleFormSubmit = (event: SyntheticEvent<HTMLFormElement>): void => {
    event.preventDefault();
    runSubmit();
  };

  const handleOpenPreview = (): void => {
    const validation = validateForm();
    if (validation !== null) {
      showValidationFeedback(validation);
      return;
    }
    clearValidationFeedback();
    // Превью обложки: файл -> object URL (освобождается при размонтировании
    // формы), ссылка на уже залитую обложку (edit) -> как есть.
    if (recipeFile instanceof File) {
      const objectUrl = URL.createObjectURL(recipeFile);
      createdPreviewUrlsRef.current.add(objectUrl);
      setCoverPreviewUrl(objectUrl);
    } else {
      setCoverPreviewUrl(
        typeof recipeFile === "string" && recipeFile !== ""
          ? recipeFile
          : null,
      );
    }
    setPreviewOpen(true);
  };

  const handlePublishFromPreview = (): void => {
    setPreviewOpen(false);
    runSubmit();
  };

  // Данные предпросмотра: шапка (обложка/название/теги/время/ингредиенты) + блоки.
  const selectedTags = tags
    .filter((tag) => tag.value)
    .map((tag) => ({ id: tag.id, name: tag.name }));
  // Автор в предпросмотре: текущий пользователь (рецепты пишет только он);
  // в превью имя без ссылки, как требует режим preview у SingleCardView.
  const userContext = useContext(UserContext);
  const previewAuthor = {
    id: userContext.id ?? 0,
    name:
      [userContext.first_name, userContext.last_name]
        .filter((part) => typeof part === "string" && part !== "")
        .join(" ")
        .trim() ||
      (userContext.username ?? ""),
    avatar: userContext.avatar ?? null,
  };
  const previewSoloLines = recipeIngredients
    .filter((draft) => draft.group === undefined)
    .map(
      (draft) =>
        `${draft.name} - ${String(draft.amount)} ${draft.measurement_unit}`,
    );
  const previewGroupLines = variationGroups().map((group) =>
    formatIngredientVariants({
      name: group[0]?.name ?? "",
      measurement_unit: group[0]?.measurement_unit ?? "",
      amount: Number(group[0]?.amount ?? 0),
      alternatives: group.slice(1).map((member) => ({
        id: member.id,
        name: member.name,
        measurement_unit: member.measurement_unit,
        amount: Number(member.amount),
      })),
    }),
  );

  return (
    <Main>
      <Container>
        <title>{formTitle}</title>
        <meta name="description" content={`Фудграм - ${formTitle}`} />
        <meta property="og:title" content={formTitle} />
        <Title title={formTitle} />
        <Form className={styles.form} onSubmit={handleFormSubmit}>
          <div
            ref={nameAnchorRef}
            className={cn(styles.section, {
              [styles.validationHighlight]: highlightAnchor === "name",
            })}
          >
            <Input
              label="Название рецепта"
              onChange={(event: ChangeEvent<HTMLInputElement>) => {
                clearValidationFeedback();
                setIngredientError("");
                const nextValue = event.target.value;
                setRecipeName(nextValue);
              }}
              value={recipeName}
            />
            {validationHint?.anchor === "name" && (
              <p role="alert" className={styles.validationMessage}>
                {validationHint.message}
              </p>
            )}
          </div>
          <div
            ref={tagsAnchorRef}
            className={cn(styles.tagsBlock, styles.section, {
              [styles.validationHighlight]: highlightAnchor === "tags",
            })}
          >
            <div className={styles.tagsHeader}>
              <label className={styles.blocksLabel}>Теги</label>
              <span className={styles.tagsCounter}>
                {String(selectedTagsCount)}/{String(MAX_RECIPE_TAGS)}
              </span>
            </div>
            <div className={styles.tagSearchRow}>
              <Input
                aria-label="Поиск тега"
                inputClassName={styles.tagSearchInput}
                placeholder="Название тега"
                value={tagSearch}
                disabled={tagsAtLimit}
                onChange={(event: ChangeEvent<HTMLInputElement>) => {
                  setTagError("");
                  setTagSearch(event.target.value);
                  setShowTagOptions(true);
                }}
                onFocus={() => {
                  setShowTagOptions(true);
                }}
                onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    addTagFromSearch();
                  }
                }}
              />
              <div
                className={cn(styles.tagAddButton, {
                  [styles.tagAddButtonDisabled]: tagsAtLimit,
                })}
                onClick={() => {
                  if (!tagsAtLimit) {
                    addTagFromSearch();
                  }
                }}
              >
                Добавить
              </div>
              {showTagDropdown && (
                <div className={styles.tagOptions}>
                  {matchingTags.map((tag) => (
                    <div
                      key={tag.id}
                      className={styles.tagOption}
                      onClick={() => {
                        handleTagsChange(tag.id);
                        setTagSearch("");
                        setShowTagOptions(false);
                      }}
                    >
                      {tag.name}
                    </div>
                  ))}
                  {canOfferNewTag && (
                    <div
                      className={styles.tagOption}
                      onClick={() => {
                        addTagFromSearch();
                      }}
                    >
                      Добавить «{tagSearch.trim()}»
                    </div>
                  )}
                </div>
              )}
            </div>
            {tagsAtLimit && (
              <p className={styles.tagsLimitNote}>
                Максимум {String(MAX_RECIPE_TAGS)} тегов
              </p>
            )}
            {tagError && <p className={styles.error}>{tagError}</p>}
            {selectedTagChips.length > 0 && (
              <div className={styles.tagChips}>
                {selectedTagChips.map((tag) => (
                  <div
                    key={tag.id}
                    className={cn(styles.tagChip, {
                      [styles.tagChipDuplicate]: duplicateTagId === tag.id,
                    })}
                  >
                    <span className={styles.tagChipName}>{tag.name}</span>
                    <span
                      className={styles.tagChipRemove}
                      title="Убрать тег"
                      onClick={() => {
                        handleRemoveTag(tag.id);
                      }}
                    >
                      <Icons.IngredientDelete />
                    </span>
                  </div>
                ))}
              </div>
            )}
            {validationHint?.anchor === "tags" && (
              <p role="alert" className={styles.validationMessage}>
                {validationHint.message}
              </p>
            )}
          </div>
          <div
            ref={ingredientsAnchorRef}
            className={cn(styles.section, {
              [styles.validationHighlight]: highlightAnchor === "ingredients",
            })}
          >
            <div className={styles.ingredientsInputs}>
              <Input
                label="Ингредиенты"
                className={styles.ingredientsNameInput}
                inputClassName={styles.ingredientsInput}
                placeholder="Начните вводить название"
                onChange={(event: ChangeEvent<HTMLInputElement>) => {
                  clearValidationFeedback();
                  setIngredientError("");
                  const nextValue = event.target.value;
                  setIngredientValue({
                    ...ingredientValue,
                    name: nextValue,
                    // название меняется вручную: прежний выбор сбрасывается
                    id: null,
                  });
                }}
                onFocus={() => {
                  setShowIngredients(true);
                }}
                value={ingredientValue.name}
              />
              <div className={styles.ingredientsAmountInputContainer}>
                <p className={styles.amountText}>в количестве </p>
                <Input
                  onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      setIngredientError(handleAddIngredient() ?? "");
                    }
                  }}
                  className={styles.ingredientsAmountInput}
                  inputClassName={styles.ingredientsAmountValue}
                  onChange={(event: ChangeEvent<HTMLInputElement>) => {
                    clearValidationFeedback();
                    setIngredientError("");
                    const nextValue = event.target.value;
                    setIngredientValue({
                      ...ingredientValue,
                      amount: nextValue,
                    });
                  }}
                  placeholder="0"
                  value={ingredientValue.amount}
                  type="number"
                />
                {ingredientValue.measurement_unit !== "" && (
                  <div className={styles.measurementUnit}>
                    {ingredientValue.measurement_unit}
                  </div>
                )}
              </div>
              {showIngredients && visibleIngredients.length > 0 && (
                <IngredientsSearch
                  ingredients={visibleIngredients}
                  onClick={(ingredient) => {
                    handleIngredientAutofill(ingredient);
                    setIngredients([]);
                    setShowIngredients(false);
                  }}
                />
              )}
            </div>
            {canCreateIngredient && (
              <div className={styles.customIngredient}>
                {isCreatingIngredient ? (
                  <div className={styles.customIngredientRow}>
                    <Input
                      label={`Единица измерения для «${ingredientValue.name.trim()}»`}
                      inputClassName={styles.customIngredientUnitInput}
                      placeholder="г, мл, шт…"
                      value={newIngredientUnit}
                      list="ingredient-units"
                      onChange={(event: ChangeEvent<HTMLInputElement>) => {
                        setIngredientError("");
                        setNewIngredientUnit(event.target.value);
                      }}
                      onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
                        if (event.key === "Enter") {
                          event.preventDefault();
                          handleCreateIngredient();
                        }
                      }}
                    />
                    <datalist id="ingredient-units">
                      {knownUnits.map((unit) => (
                        <option key={unit} value={unit} />
                      ))}
                    </datalist>
                    <div
                      className={styles.customIngredientCreate}
                      onClick={() => {
                        handleCreateIngredient();
                      }}
                    >
                      {createIngredientMutation.isPending
                        ? "Создаём…"
                        : "Создать и выбрать"}
                    </div>
                    <div
                      className={styles.customIngredientCancel}
                      onClick={() => {
                        setIsCreatingIngredient(false);
                        setNewIngredientUnit("");
                      }}
                    >
                      Отмена
                    </div>
                  </div>
                ) : (
                  <div
                    className={styles.customIngredientOffer}
                    onClick={() => {
                      setIsCreatingIngredient(true);
                    }}
                  >
                    Добавить «{ingredientValue.name.trim()}»
                  </div>
                )}
              </div>
            )}
            <div
              className={styles.ingredientAdd}
              onClick={() => {
                setIngredientError(handleAddIngredient() ?? "");
              }}
            >
              Добавить ингредиент
            </div>
            {ingredientError && (
              <p className={cn(styles.error, styles.errorIngredient)}>
                {ingredientError}
              </p>
            )}
            <div className={styles.ingredientsAdded}>
              {recipeIngredients.map((ingredient) => {
                const isSelected = ingredientSelection.includes(ingredient.id);
                return (
                  <div
                    className={cn(styles.ingredientsAddedItem, {
                      [styles.ingredientsAddedItemGrouped]:
                        ingredient.group !== undefined,
                      [styles.ingredientsAddedItemSelected]: isSelected,
                    })}
                    key={ingredient.id}
                  >
                    <span className={styles.ingredientsAddedItemTitle}>
                      {ingredient.name}
                    </span>{" "}
                    {mode === "create" ? <span>, </span> : <span>-</span>}{" "}
                    <span>
                      {ingredient.amount}
                      {ingredient.measurement_unit}
                    </span>{" "}
                    <span
                      className={styles.ingredientsAddedItemVariants}
                      title={
                        ingredient.group !== undefined
                          ? "Разъединить альтернативы"
                          : "Объединить как альтернативы"
                      }
                      onClick={() => {
                        if (ingredient.group !== undefined) {
                          handleUngroupAlternatives(ingredient.id);
                        } else {
                          toggleIngredientSelection(ingredient.id);
                        }
                      }}
                    >
                      или
                    </span>{" "}
                    <span
                      className={styles.ingredientsAddedItemRemove}
                      onClick={() => {
                        handleRemoveIngredient(ingredient.id);
                      }}
                    >
                      <Icons.IngredientDelete />
                    </span>
                  </div>
                );
              })}
            </div>
            {ingredientSelection.length >= 2 && (
              <div className={styles.variationActions}>
                <div
                  className={styles.variationMerge}
                  onClick={() => {
                    handleMergeAlternatives();
                  }}
                >
                  Объединить как альтернативы ({ingredientSelection.length})
                </div>
                <div
                  className={styles.variationCancel}
                  onClick={() => {
                    setIngredientSelection([]);
                  }}
                >
                  Отмена
                </div>
              </div>
            )}
            {variationGroups().map((group) => (
              <p
                className={styles.variationLabel}
                key={group[0]?.id ?? group.length}
              >
                {formatIngredientVariants({
                  name: group[0]?.name ?? "",
                  measurement_unit: group[0]?.measurement_unit ?? "",
                  amount: Number(group[0]?.amount ?? 0),
                  alternatives: group.slice(1).map((member) => ({
                    id: member.id,
                    name: member.name,
                    measurement_unit: member.measurement_unit,
                    amount: Number(member.amount),
                  })),
                })}
              </p>
            ))}
            {validationHint?.anchor === "ingredients" && (
              <p role="alert" className={styles.validationMessage}>
                {validationHint.message}
              </p>
            )}
          </div>
          {isEdit && (
            <div
              className={cn(
                styles.ingredientsAmountInputContainer,
                styles.ingredientsAmountInputContainerMob,
              )}
            >
              <p className={styles.amountText}>в количестве </p>
              <Input
                className={styles.ingredientsAmountInput}
                inputClassName={styles.ingredientsAmountValue}
                onChange={(event: ChangeEvent<HTMLInputElement>) => {
                  clearValidationFeedback();
                  setIngredientError("");
                  const nextValue = event.target.value;
                  setIngredientValue({
                    ...ingredientValue,
                    amount: nextValue,
                  });
                }}
                placeholder="0"
                value={ingredientValue.amount}
              />
              {ingredientValue.measurement_unit !== "" && (
                <div className={styles.measurementUnit}>
                  {ingredientValue.measurement_unit}
                </div>
              )}
            </div>
          )}
          <div
            ref={timeAnchorRef}
            className={cn(styles.cookingTime, styles.section, {
              [styles.validationHighlight]: highlightAnchor === "time",
            })}
          >
            <Input
              label="Время приготовления"
              className={styles.ingredientsTimeInput}
              inputClassName={styles.ingredientsTimeValue}
              onChange={(event: ChangeEvent<HTMLInputElement>) => {
                clearValidationFeedback();
                const nextValue = event.target.value;
                setRecipeTime(nextValue);
              }}
              placeholder="0"
              value={recipeTime}
            />
            <div className={styles.cookingTimeUnit}>мин.</div>
            {validationHint?.anchor === "time" && (
              <p role="alert" className={styles.validationMessage}>
                {validationHint.message}
              </p>
            )}
          </div>
          <div
            ref={coverAnchorRef}
            className={cn(styles.section, {
              [styles.validationHighlight]: highlightAnchor === "cover",
            })}
          >
            <FileInput
              onChange={(file) => {
                clearValidationFeedback();
                setRecipeFile(file);
              }}
              fileTypes={["image/png", "image/jpeg"]}
              fileSize={5000}
              className={styles.fileInput}
              label="Загрузить фото"
              file={recipeFile}
            />
            {validationHint?.anchor === "cover" && (
              <p role="alert" className={styles.validationMessage}>
                {validationHint.message}
              </p>
            )}
          </div>

          <div
            ref={blocksAnchorRef}
            className={cn(styles.blocksEditor, styles.section, {
              [styles.validationHighlight]: highlightAnchor === "blocks",
            })}
          >
            <label className={styles.blocksLabel}>Контент рецепта</label>
            <p className={styles.blocksHint}>
              Блоки: текст, фото, видео, галерея. Порядок — стрелками в меню
              блока.
            </p>
            <div className={styles.blocksList}>
              {blocks.map((block, index) => (
                <div
                  className={cn(styles.blockCard, {
                    [styles.blockCardHighlight]:
                      highlightAnchor === `block:${block.localId}`,
                  })}
                  key={block.localId}
                  ref={(element) => {
                    if (element === null) {
                      blockAnchorsRef.current.delete(block.localId);
                      return;
                    }
                    blockAnchorsRef.current.set(block.localId, element);
                  }}
                >
                  {/* Контролы блока (↑ ↓ ✕): панель в потоке над телом блока, видны всегда */}
                  <div className={styles.blockControls}>
                    <button
                      type="button"
                      title="Переместить вверх"
                      aria-label="Переместить вверх"
                      className={cn(styles.blockControl, {
                        [styles.blockControlDisabled]: index === 0,
                      })}
                      disabled={index === 0}
                      onClick={() => {
                        handleMoveBlock(block.localId, "up");
                      }}
                    >
                      <Icons.ArrowUp />
                    </button>
                    <button
                      type="button"
                      title="Переместить вниз"
                      aria-label="Переместить вниз"
                      className={cn(styles.blockControl, {
                        [styles.blockControlDisabled]:
                          index === blocks.length - 1,
                      })}
                      disabled={index === blocks.length - 1}
                      onClick={() => {
                        handleMoveBlock(block.localId, "down");
                      }}
                    >
                      <Icons.ArrowDown />
                    </button>
                    <button
                      type="button"
                      title="Удалить блок"
                      aria-label="Удалить блок"
                      className={cn(
                        styles.blockControl,
                        styles.blockControlRemove,
                      )}
                      onClick={() => {
                        handleRemoveBlock(block.localId);
                      }}
                    >
                      <Icons.IngredientDelete />
                    </button>
                  </div>
                  <div className={styles.blockBody}>
                    {block.kind === "text" && (
                      <RecipeTextEditor
                        initialMarkdown={block.text}
                        placeholder={
                          blocks.findIndex(
                            (entry) => entry.kind === "text",
                          ) === index
                            ? "Расскажите рецепт…"
                            : "Ещё раздел…"
                        }
                        onChange={(markdown) => {
                          patchBlock(block.localId, { text: markdown });
                        }}
                      />
                    )}
                    {block.kind === "image" && (
                      <>
                        <div className={styles.blockFileRow}>
                          <label className={styles.blockFileButton}>
                            {block.previewUrl !== null
                              ? "Заменить фото"
                              : "Прикрепить фото"}
                            <input
                              type="file"
                              accept={IMAGE_ACCEPT.join(",")}
                              className={styles.blockFileInput}
                              onChange={(event) => {
                                handleBlockFileChange(
                                  block.localId,
                                  false,
                                  event,
                                );
                              }}
                            />
                          </label>
                          {block.status === "uploading" && (
                            <span className={styles.blockProgress}>
                              загрузка {String(block.progress)}%
                            </span>
                          )}
                          {block.status === "error" && (
                            <span className={styles.blockErrorText}>
                              {block.errorMessage}
                            </span>
                          )}
                          {block.status === "done" && block.title !== "" && (
                            <span className={styles.blockFileTitle}>
                              {block.title}
                            </span>
                          )}
                        </div>
                        {block.previewUrl !== null && (
                          <>
                            <div className={styles.blockPreviewWrap}>
                              <img
                                src={block.previewUrl}
                                alt={block.title}
                                className={cn(styles.blockPreviewImage, {
                                  [styles.blockPreviewImageWide]:
                                    block.layout === "wide",
                                })}
                              />
                            </div>
                            {/* Разметка переключается после загрузки фото */}
                            <div
                              className={styles.blockLayoutToggle}
                              role="group"
                              aria-label="Разметка фото"
                            >
                              {IMAGE_LAYOUT_OPTIONS.map((layout) => (
                                <button
                                  key={layout}
                                  type="button"
                                  title={IMAGE_LAYOUT_TITLES[layout]}
                                  aria-pressed={block.layout === layout}
                                  className={cn(styles.blockLayoutOption, {
                                    [styles.blockLayoutOptionActive]:
                                      block.layout === layout,
                                  })}
                                  onClick={() => {
                                    patchBlock(block.localId, { layout });
                                  }}
                                >
                                  {IMAGE_LAYOUT_LABELS[layout]}
                                </button>
                              ))}
                            </div>
                          </>
                        )}
                      </>
                    )}
                    {block.kind === "video" && (
                      <>
                        <div className={styles.blockVideoToggle}>
                          <button
                            type="button"
                            className={cn(styles.blockVideoOption, {
                              [styles.blockVideoOptionActive]:
                                block.source === "file",
                            })}
                            onClick={() => {
                              patchBlock(block.localId, { source: "file" });
                            }}
                          >
                            Файл
                          </button>
                          <button
                            type="button"
                            aria-label="Видео: ссылка"
                            className={cn(styles.blockVideoOption, {
                              [styles.blockVideoOptionActive]:
                                block.source === "link",
                            })}
                            onClick={() => {
                              patchBlock(block.localId, { source: "link" });
                            }}
                          >
                            Ссылка
                          </button>
                        </div>
                        {block.source === "file" && (
                          <>
                            <div className={styles.blockFileRow}>
                              <label className={styles.blockFileButton}>
                                {block.file !== null
                                  ? "Заменить видео"
                                  : "Выбрать видео"}
                                <input
                                  type="file"
                                  accept={VIDEO_ACCEPT.join(",")}
                                  className={styles.blockFileInput}
                                  onChange={(event) => {
                                    handleBlockFileChange(
                                      block.localId,
                                      true,
                                      event,
                                    );
                                  }}
                                />
                              </label>
                              {block.status === "uploading" && (
                                <span className={styles.blockProgress}>
                                  загрузка {String(block.progress)}%
                                </span>
                              )}
                              {block.status === "error" && (
                                <span className={styles.blockErrorText}>
                                  {block.errorMessage}
                                </span>
                              )}
                              {block.status === "done" &&
                                block.title !== "" && (
                                  <span className={styles.blockFileTitle}>
                                    {block.title}
                                  </span>
                                )}
                            </div>
                            {/* Превью видео: как на статье (нативный плеер) */}
                            {block.previewUrl !== null && (
                              <video
                                src={block.previewUrl}
                                controls
                                preload="metadata"
                                className={styles.blockPreviewVideo}
                              >
                                <track kind="captions" />
                              </video>
                            )}
                          </>
                        )}
                        {block.source === "link" && (
                          <div>
                            <Input
                              inputClassName={styles.blockLinkInput}
                              placeholder="https://ссылка на видео"
                              value={block.url}
                              onChange={(
                                event: ChangeEvent<HTMLInputElement>,
                              ) => {
                                patchBlock(block.localId, {
                                  url: event.target.value,
                                });
                              }}
                            />
                            {block.url.trim() !== "" &&
                              !isHttpsUrl(block.url.trim()) && (
                                <p className={styles.blockErrorText}>
                                  Ссылка должна начинаться с https://
                                </p>
                              )}
                          </div>
                        )}
                      </>
                    )}
                    {block.kind === "video_link" && (
                      <div>
                        <Input
                          inputClassName={styles.blockLinkInput}
                          placeholder="https://ссылка на видео"
                          value={block.url}
                          onChange={(event: ChangeEvent<HTMLInputElement>) => {
                            patchBlock(block.localId, {
                              url: event.target.value,
                            });
                          }}
                        />
                        {block.url.trim() !== "" &&
                          !isHttpsUrl(block.url.trim()) && (
                            <p className={styles.blockErrorText}>
                              Ссылка должна начинаться с https://
                            </p>
                          )}
                      </div>
                    )}
                    {block.kind === "gallery" && (
                      <>
                        <label className={styles.blockFileButton}>
                          {block.entries.length > 0
                            ? "Добавить фото"
                            : "Выбрать фото"}
                          <input
                            type="file"
                            multiple
                            accept={IMAGE_ACCEPT.join(",")}
                            className={styles.blockFileInput}
                            onChange={(event) => {
                              handleGalleryFilesChange(block.localId, event);
                            }}
                          />
                        </label>
                        {block.entries.length > 0 && (
                          <div className={styles.galleryEditorGrid}>
                            {block.entries.map((entry) => (
                              <div
                                className={styles.galleryEditorThumb}
                                key={entry.localId}
                              >
                                {entry.previewUrl !== null && (
                                  <img
                                    src={entry.previewUrl}
                                    alt={entry.title}
                                    className={styles.galleryEditorImage}
                                  />
                                )}
                                {entry.status === "uploading" && (
                                  <span className={styles.galleryEditorBadge}>
                                    {String(entry.progress)}%
                                  </span>
                                )}
                                {entry.status === "error" && (
                                  <span
                                    className={cn(
                                      styles.galleryEditorBadge,
                                      styles.galleryEditorBadgeError,
                                    )}
                                    title={entry.errorMessage}
                                  >
                                    ошибка
                                  </span>
                                )}
                                <span
                                  className={styles.galleryEditorRemove}
                                  title="Удалить фото"
                                  onClick={() => {
                                    handleRemoveGalleryEntry(
                                      block.localId,
                                      entry.localId,
                                    );
                                  }}
                                >
                                  <Icons.IngredientDelete />
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                        {galleryErrorLines(block.entries).length > 0 && (
                          <div className={styles.galleryEditorErrors}>
                            {galleryErrorLines(block.entries).map(
                              (errorLine) => (
                                <span key={errorLine.entryKey}>
                                  {errorLine.text}
                                </span>
                              ),
                            )}
                          </div>
                        )}
                        {/* Вариант показа галереи: видимый segmented-control
                            под миниатюрами (контрол рядом с тем, что меняет) */}
                        {block.entries.length > 0 && (
                          <div
                            className={styles.blockLayoutToggle}
                            role="group"
                            aria-label="Разметка галереи"
                          >
                            {GALLERY_LAYOUT_OPTIONS.map((layout) => (
                              <button
                                key={layout}
                                type="button"
                                title={GALLERY_LAYOUT_TITLES[layout]}
                                aria-pressed={block.layout === layout}
                                className={cn(styles.blockLayoutOption, {
                                  [styles.blockLayoutOptionActive]:
                                    block.layout === layout,
                                })}
                                onClick={() => {
                                  patchBlock(block.localId, { layout });
                                }}
                              >
                                {GALLERY_LAYOUT_LABELS[layout]}
                              </button>
                            ))}
                          </div>
                        )}
                      </>
                    )}
                  </div>
                  {validationHint?.anchor === `block:${block.localId}` && (
                    <p role="alert" className={styles.validationMessage}>
                      {validationHint.message}
                    </p>
                  )}
                </div>
              ))}
            </div>
            {blocksError && <p className={styles.error}>{blocksError}</p>}
            {/* Зона добавления: компактный ряд ghost-кнопок под последним блоком */}
            <div className={styles.blocksAddRow}>
              <div
                className={styles.blocksAddButton}
                role="button"
                tabIndex={0}
                onClick={() => {
                  handleAddBlock("text");
                }}
              >
                + Текст
              </div>
              <div
                className={styles.blocksAddButton}
                role="button"
                tabIndex={0}
                onClick={() => {
                  handleAddBlock("image");
                }}
              >
                + Фото
              </div>
              <div
                className={styles.blocksAddButton}
                role="button"
                tabIndex={0}
                onClick={() => {
                  handleAddBlock("video");
                }}
              >
                + Видео
              </div>
              <div
                className={styles.blocksAddButton}
                role="button"
                tabIndex={0}
                onClick={() => {
                  handleAddBlock("gallery");
                }}
              >
                + Галерея
              </div>
            </div>
            {validationHint?.anchor === "blocks" && (
              <p role="alert" className={styles.validationMessage}>
                {validationHint.message}
              </p>
            )}
          </div>

          <div className={styles.actions}>
            <Button
              modifier="style_light"
              type="button"
              clickHandler={handleOpenPreview}
              className={styles.button}
            >
              Предпросмотр
            </Button>
            {isEdit ? (
              <>
                <Button
                  modifier="style_dark"
                  type="submit"
                  className={styles.button}
                >
                  Сохранить
                </Button>
                <div
                  className={styles.deleteRecipe}
                  onClick={() => {
                    deleteMutation.mutate();
                  }}
                >
                  Удалить
                </div>
              </>
            ) : (
              <Button
                modifier="style_dark"
                type="submit"
                className={styles.button}
              >
                Опубликовать
              </Button>
            )}
          </div>
          {/* У кнопки: только ошибки сервера: подсказки валидации живут у якорей */}
          {submitError.submitError !== "" && (
            <p className={styles.error}>{submitError.submitError}</p>
          )}
        </Form>
      </Container>
      {previewOpen && (
        <div
          className={styles.previewOverlay}
          role="dialog"
          aria-label="Предпросмотр рецепта"
        >
          <div className={styles.previewTop}>
            <h2 className={styles.previewHeading}>Предпросмотр</h2>
            <div className={styles.previewActions}>
              <Button
                modifier="style_dark"
                type="button"
                clickHandler={handlePublishFromPreview}
              >
                Опубликовать
              </Button>
              <div
                className={styles.previewReturn}
                onClick={() => {
                  setPreviewOpen(false);
                }}
              >
                Вернуться к редактированию
              </div>
            </div>
          </div>
          {/* Рецепт той же вёрсткой, что страница: SingleCardView в режиме
              preview: тот же Container, те же классы single-card, но без
              кнопок-мутаций и с автором без ссылки. */}
          <Container>
            <SingleCardView
              mode="preview"
              image={coverPreviewUrl}
              name={recipeName}
              author={previewAuthor}
              tags={selectedTags}
              cookingTime={Number(recipeTime)}
              ingredientLines={[...previewSoloLines, ...previewGroupLines]}
              blocks={blockViewsFromDrafts(blocks)}
            />
          </Container>
        </div>
      )}
    </Main>
  );
}

export default RecipeForm;
