import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type {
  ChangeEvent,
  KeyboardEvent,
  ReactElement,
  SyntheticEvent,
} from "react";
import { useNavigate } from "react-router";
import cn from "classnames";
import { api } from "../../api";
import type { RecipeAttachmentInput, RecipeAttachmentOut } from "../../api";
import {
  ATTACHMENT_IMAGE_CONTENT_TYPES,
  ATTACHMENT_VIDEO_CONTENT_TYPES,
  MAX_ATTACHMENT_IMAGE_BYTES,
  MAX_ATTACHMENT_VIDEO_BYTES,
  isVideoContentType,
  uploadKeyFromUrl,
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
import { parseVideoUrl } from "../../utils/video-links";
import { Button } from "../button";
import { CheckboxGroup } from "../checkbox-group";
import { Container } from "../container";
import { FileInput } from "../file-input";
import { Form } from "../form";
import { Icons } from "../icons";
import { IngredientsSearch } from "../ingredients-search";
import { Input } from "../input";
import { Main } from "../main";
import { Textarea } from "../textarea";
import { Title } from "../title";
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

const ACCEPTED_ATTACHMENT_TYPES = [
  ...ATTACHMENT_IMAGE_CONTENT_TYPES,
  ...ATTACHMENT_VIDEO_CONTENT_TYPES,
];

/** Допустимые к загрузке типы показываем пользователю в подписи. */
const ACCEPT_LABEL = `${ATTACHMENT_IMAGE_CONTENT_TYPES.join(", ")}, ${ATTACHMENT_VIDEO_CONTENT_TYPES.join(", ")}`;

/**
 * Черновик вложения в форме. kind="file" — фото/видео файлом (заливается
 * через presign + PUT сразу при выборе), kind="link" — внешняя ссылка на видео.
 */
interface AttachmentDraft {
  localId: string;
  kind: "file" | "link";
  isVideo: boolean;
  /** Для link — введённый URL; для файла после загрузки — public_url из presign. */
  url: string;
  file: File | null;
  /** Превью картинки: object URL локального файла или url с сервера. */
  previewUrl: string | null;
  title: string;
  uploadKey: string | null;
  status: "pending" | "uploading" | "done" | "error";
  progress: number;
  errorMessage: string;
}

export interface RecipeFormProps {
  mode: RecipeFormMode;
  /** id рецепта; обязателен для mode="edit". */
  recipeId?: number | undefined;
  onItemDelete?: (() => void) | undefined;
}

/** Черновик вложения из детального ответа (вложение уже на сервере). */
function attachmentDraftFromRecipe(
  attachment: RecipeAttachmentOut,
): AttachmentDraft {
  if (attachment.kind === "link") {
    let host = attachment.url;
    try {
      host = new URL(attachment.url).hostname;
    } catch {
      // оставляем сырую строку
    }
    return {
      localId: `attachment-${String(attachment.id)}`,
      kind: "link",
      isVideo: true,
      url: attachment.url,
      file: null,
      previewUrl: null,
      uploadKey: null,
      status: "done",
      progress: 100,
      title: host,
      errorMessage: "",
    };
  }
  return {
    localId: `attachment-${String(attachment.id)}`,
    kind: "file",
    isVideo: attachment.kind === "video",
    url: attachment.url,
    file: null,
    previewUrl: attachment.kind === "image" ? attachment.url : null,
    uploadKey: uploadKeyFromUrl(attachment.url),
    status: "done",
    progress: 100,
    title: attachment.url.split("/").at(-1) ?? "вложение",
    errorMessage: "",
  };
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
  const [recipeText, setRecipeText] = useState("");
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

  // Вариации ингредиентов («или то, или то»)
  const [ingredientSelection, setIngredientSelection] = useState<number[]>([]);

  // Вложения (фото / видео файлом / ссылка)
  const [attachmentDrafts, setAttachmentDrafts] = useState<AttachmentDraft[]>(
    [],
  );
  const [attachmentError, setAttachmentError] = useState("");
  const [videoLinkValue, setVideoLinkValue] = useState("");
  const initialAttachmentCountRef = useRef(0);
  const createdPreviewUrlsRef = useRef<Set<string>>(new Set());

  // Пользовательские теги
  const [newTagName, setNewTagName] = useState("");
  const [tagError, setTagError] = useState("");

  const visibleIngredients = ingredientValue.name === "" ? [] : ingredients;

  /** Единицы измерения, известные из результатов поиска — для datalist. */
  const knownUnits = Array.from(
    new Set(
      ingredients
        .map((ingredient) => ingredient.measurement_unit)
        .filter((unit) => unit !== ""),
    ),
  );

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
        setTags(tagsList.map((tag) => ({ ...tag, value: true })));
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
          text,
          attachments,
        } = response;
        setRecipeText(text);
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
        initialAttachmentCountRef.current = attachments.length;
        setAttachmentDrafts(attachments.map(attachmentDraftFromRecipe));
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

  const handleTagsChange = (tagId: number | string): void => {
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

  // ── Кастомный ингредиент ────────────────────────────────────────────────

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

  // ── Пользовательские теги ───────────────────────────────────────────────

  const createTagMutation = useMutation({
    mutationFn: (name: string) => api.tags.createTag({ name }),
    onSuccess: (created) => {
      setTags((prevTags) => {
        const existing = prevTags.find((tag) => tag.id === created.id);
        if (existing !== undefined) {
          // 200: тег уже существовал — просто выбираем его.
          return prevTags.map((tag) =>
            tag.id === created.id ? { ...tag, value: true } : tag,
          );
        }
        return [...prevTags, { ...created, value: true }];
      });
      setNewTagName("");
      setTagError("");
    },
    onError: (error: unknown) => {
      setTagError(getErrorMessage(error));
    },
  });

  const handleCreateTag = (): void => {
    const name = newTagName.trim();
    if (name === "") {
      setTagError("Введите название тега");
      return;
    }
    // Дубль среди всех известных тегов — не создаём второй чип, выбираем.
    const duplicate = tags.find(
      (tag) => tag.name.trim().toLowerCase() === name.toLowerCase(),
    );
    if (duplicate !== undefined) {
      setTags((prevTags) =>
        prevTags.map((tag) =>
          tag.id === duplicate.id ? { ...tag, value: true } : tag,
        ),
      );
      setNewTagName("");
      setTagError("");
      return;
    }
    createTagMutation.mutate(name);
  };

  // ── Вложения ────────────────────────────────────────────────────────────

  const patchAttachmentDraft = (
    localId: string,
    patch: Partial<AttachmentDraft>,
  ): void => {
    setAttachmentDrafts((prevDrafts) =>
      prevDrafts.map((draft) =>
        draft.localId === localId ? { ...draft, ...patch } : draft,
      ),
    );
  };

  const startAttachmentUpload = (localId: string, file: File): void => {
    void api.uploads
      .uploadAttachment(file, (percent) => {
        patchAttachmentDraft(localId, { progress: percent });
      })
      .then((presign) => {
        patchAttachmentDraft(localId, {
          status: "done",
          progress: 100,
          uploadKey: presign.object_key,
          url: presign.public_url,
          errorMessage: "",
        });
      })
      .catch((error: unknown) => {
        patchAttachmentDraft(localId, {
          status: "error",
          errorMessage: getErrorMessage(error),
        });
      });
  };

  const handleAttachmentFilesChange = (
    event: ChangeEvent<HTMLInputElement>,
  ): void => {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (files.length === 0) {
      return;
    }
    setAttachmentError("");
    for (const file of files) {
      const isVideo = isVideoContentType(file.type);
      const maxBytes = isVideo
        ? MAX_ATTACHMENT_VIDEO_BYTES
        : MAX_ATTACHMENT_IMAGE_BYTES;
      if (
        !(ACCEPTED_ATTACHMENT_TYPES as readonly string[]).includes(file.type)
      ) {
        setAttachmentError(
          `Файл «${file.name}»: поддерживаются ${ACCEPT_LABEL}`,
        );
        continue;
      }
      if (file.size > maxBytes) {
        setAttachmentError(
          `Файл «${file.name}»: не больше ${String(Math.round(maxBytes / (1024 * 1024)))} МБ`,
        );
        continue;
      }
      const localId = crypto.randomUUID();
      const previewUrl = isVideo ? null : URL.createObjectURL(file);
      if (previewUrl !== null) {
        createdPreviewUrlsRef.current.add(previewUrl);
      }
      setAttachmentDrafts((prevDrafts) => [
        ...prevDrafts,
        {
          localId,
          kind: "file",
          isVideo,
          url: "",
          file,
          previewUrl,
          title: file.name,
          uploadKey: null,
          status: "uploading",
          progress: 0,
          errorMessage: "",
        },
      ]);
      startAttachmentUpload(localId, file);
    }
  };

  const handleAddVideoLink = (): void => {
    const candidate = videoLinkValue.trim();
    let parsed: URL | null = null;
    try {
      parsed = new URL(candidate);
    } catch {
      parsed = null;
    }
    if (parsed?.protocol !== "https:") {
      setAttachmentError("Ссылка на видео должна начинаться с https://");
      return;
    }
    const embed = parseVideoUrl(candidate);
    setAttachmentDrafts((prevDrafts) => [
      ...prevDrafts,
      {
        localId: crypto.randomUUID(),
        kind: "link",
        isVideo: true,
        url: candidate,
        file: null,
        previewUrl: null,
        uploadKey: null,
        status: "done",
        progress: 100,
        title: embed !== null ? embed.provider : parsed.hostname,
        errorMessage: "",
      },
    ]);
    setVideoLinkValue("");
    setAttachmentError("");
  };

  const handleRemoveAttachment = (localId: string): void => {
    setAttachmentDrafts((prevDrafts) =>
      prevDrafts.filter((draft) => draft.localId !== localId),
    );
  };

  /** payload attachments: только загрузенные файлы и валидные ссылки. */
  const buildAttachmentsPayload = (): RecipeAttachmentInput[] | undefined => {
    const payload: RecipeAttachmentInput[] = [];
    for (const draft of attachmentDrafts) {
      if (draft.kind === "link") {
        payload.push({ kind: "link", url: draft.url });
        continue;
      }
      if (draft.uploadKey !== null) {
        payload.push(
          draft.isVideo
            ? { kind: "video", upload_key: draft.uploadKey }
            : { kind: "image", upload_key: draft.uploadKey },
        );
      }
    }
    const removedAll =
      payload.length === 0 && initialAttachmentCountRef.current > 0;
    return payload.length > 0 || removedAll ? payload : undefined;
  };

  // ── Вариации («или то, или то») ─────────────────────────────────────────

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

  /** Группы вариаций для подписи «X или Y». */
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

  const checkIfDisabled = (): boolean => {
    if (
      recipeText === "" ||
      recipeName === "" ||
      recipeIngredients.length === 0 ||
      recipeTime === "" ||
      recipeFile === "" ||
      recipeFile === null
    ) {
      setSubmitError({ submitError: "Заполните все поля!" });
      return true;
    }

    if (tags.filter((tag) => tag.value).length === 0) {
      setSubmitError({ submitError: "Выберите хотя бы один тег" });
      return true;
    }
    return false;
  };

  const submitMutation = useMutation({
    mutationFn: (): Promise<void> => {
      const attachmentsPayload = buildAttachmentsPayload();
      const payload = {
        text: recipeText,
        name: recipeName,
        ingredients: buildIngredientsPayload(recipeIngredients),
        tags: tags.filter((tag) => tag.value).map((tag) => tag.slug),
        cooking_time: Number(recipeTime),
      };
      if (isEdit && recipeId !== undefined) {
        return api.recipes
          .updateRecipe(recipeId, {
            ...payload,
            ...(attachmentsPayload !== undefined
              ? { attachments: attachmentsPayload }
              : {}),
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
          ...(attachmentsPayload !== undefined
            ? { attachments: attachmentsPayload }
            : {}),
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

  const handleFormSubmit = (event: SyntheticEvent<HTMLFormElement>): void => {
    event.preventDefault();
    const busyAttachment = attachmentDrafts.find(
      (draft) => draft.status !== "done",
    );
    if (busyAttachment !== undefined) {
      setSubmitError({
        submitError:
          busyAttachment.status === "error"
            ? "Удалите вложение, которое не удалось загрузить"
            : "Дождитесь загрузки вложений",
      });
      return;
    }
    if (checkIfDisabled()) {
      return;
    }
    submitMutation.mutate();
  };

  return (
    <Main>
      <Container>
        <title>{formTitle}</title>
        <meta name="description" content={`Фудграм - ${formTitle}`} />
        <meta property="og:title" content={formTitle} />
        <Title title={formTitle} />
        <Form className={styles.form} onSubmit={handleFormSubmit}>
          <Input
            label="Название рецепта"
            onChange={(event: ChangeEvent<HTMLInputElement>) => {
              setSubmitError({ submitError: "" });
              setIngredientError("");
              const nextValue = event.target.value;
              setRecipeName(nextValue);
            }}
            value={recipeName}
            className={styles.mb36}
          />
          <CheckboxGroup
            label="Теги"
            emptyText="Нет загруженных тегов"
            values={tags}
            className={styles.checkboxGroup}
            labelClassName={styles.checkboxGroupLabel}
            handleChange={handleTagsChange}
          />
          <div className={styles.tagCreate}>
            <Input
              label="Новый тег"
              inputClassName={styles.tagCreateInput}
              placeholder="Например, Постное"
              value={newTagName}
              onChange={(event: ChangeEvent<HTMLInputElement>) => {
                setTagError("");
                setNewTagName(event.target.value);
              }}
              onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  handleCreateTag();
                }
              }}
            />
            <div
              className={styles.tagCreateButton}
              onClick={() => {
                handleCreateTag();
              }}
            >
              Добавить
            </div>
            {tagError && <p className={styles.error}>{tagError}</p>}
          </div>
          <div>
            <div className={styles.ingredientsInputs}>
              <Input
                label="Ингредиенты"
                className={styles.ingredientsNameInput}
                inputClassName={styles.ingredientsInput}
                placeholder="Начните вводить название"
                onChange={(event: ChangeEvent<HTMLInputElement>) => {
                  setSubmitError({ submitError: "" });
                  setIngredientError("");
                  const nextValue = event.target.value;
                  setIngredientValue({
                    ...ingredientValue,
                    name: nextValue,
                    // название меняется вручную — прежний выбор сбрасывается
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
                    setSubmitError({ submitError: "" });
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
                  setSubmitError({ submitError: "" });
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
          <div className={styles.cookingTime}>
            <Input
              label="Время приготовления"
              className={styles.ingredientsTimeInput}
              inputClassName={styles.ingredientsTimeValue}
              onChange={(event: ChangeEvent<HTMLInputElement>) => {
                const nextValue = event.target.value;
                setRecipeTime(nextValue);
              }}
              placeholder="0"
              value={recipeTime}
            />
            <div className={styles.cookingTimeUnit}>мин.</div>
          </div>
          <Textarea
            label="Описание рецепта"
            onChange={(event: ChangeEvent<HTMLTextAreaElement>) => {
              const nextValue = event.target.value;
              setRecipeText(nextValue);
            }}
            value={recipeText}
            placeholder="Опишите действия"
          />
          <FileInput
            onChange={(file) => {
              setRecipeFile(file);
            }}
            fileTypes={["image/png", "image/jpeg"]}
            fileSize={5000}
            className={styles.fileInput}
            label="Загрузить фото"
            file={recipeFile}
          />

          <div className={styles.attachmentsBlock}>
            <label className={styles.attachmentsLabel}>Вложения</label>
            <p className={styles.attachmentsHint}>
              Фото или видео: {ACCEPT_LABEL}. Картинки до 10 МБ, видео до 100
              МБ; изображения конвертируются в AVIF.
            </p>
            <div className={styles.attachmentsControls}>
              <label className={styles.attachmentsFileButton}>
                Добавить фото/видео файлом
                <input
                  type="file"
                  multiple
                  accept={ACCEPTED_ATTACHMENT_TYPES.join(",")}
                  className={styles.attachmentsFileInput}
                  onChange={handleAttachmentFilesChange}
                />
              </label>
              <div className={styles.attachmentsLinkRow}>
                <Input
                  inputClassName={styles.attachmentsLinkInput}
                  placeholder="https://ссылка на видео"
                  value={videoLinkValue}
                  onChange={(event: ChangeEvent<HTMLInputElement>) => {
                    setAttachmentError("");
                    setVideoLinkValue(event.target.value);
                  }}
                  onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      handleAddVideoLink();
                    }
                  }}
                />
                <div
                  className={styles.attachmentsLinkAdd}
                  onClick={() => {
                    handleAddVideoLink();
                  }}
                >
                  Добавить ссылку
                </div>
              </div>
            </div>
            {attachmentError && (
              <p className={styles.error}>{attachmentError}</p>
            )}
            {attachmentDrafts.length > 0 && (
              <ul className={styles.attachmentsList}>
                {attachmentDrafts.map((draft) => (
                  <li
                    className={styles.attachmentsListItem}
                    key={draft.localId}
                  >
                    {draft.previewUrl !== null && (
                      <img
                        src={draft.previewUrl}
                        alt={draft.title}
                        className={styles.attachmentsPreview}
                      />
                    )}
                    {draft.previewUrl === null && (
                      <Icons.PlayIcon
                        className={styles.attachmentsVideoIcon}
                      />
                    )}
                    <span
                      className={styles.attachmentsTitle}
                      title={draft.kind === "link" ? draft.url : draft.title}
                    >
                      {draft.kind === "link" ? "Ссылка: " : ""}
                      {draft.title}
                    </span>
                    {draft.status === "uploading" && (
                      <span className={styles.attachmentsProgress}>
                        загрузка {String(draft.progress)}%
                      </span>
                    )}
                    {draft.status === "error" && (
                      <span className={styles.attachmentsErrorText}>
                        {draft.errorMessage}
                      </span>
                    )}
                    <span
                      className={styles.attachmentsRemove}
                      title="Удалить вложение"
                      onClick={() => {
                        handleRemoveAttachment(draft.localId);
                      }}
                    >
                      <Icons.ReceiptDelete />
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {isEdit ? (
            <div className={styles.actions}>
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
            </div>
          ) : (
            <Button
              modifier="style_dark"
              type="submit"
              className={styles.button}
            >
              Создать рецепт
            </Button>
          )}
          {submitError.submitError && (
            <p className={styles.error}>{submitError.submitError}</p>
          )}
        </Form>
      </Container>
    </Main>
  );
}

export default RecipeForm;
