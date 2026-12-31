import { useMutation } from "@tanstack/react-query";
import { useContext, useEffect, useRef, useState } from "react";
import type {
  ChangeEvent,
  ReactElement,
  RefObject,
  SyntheticEvent,
} from "react";
import { useNavigate } from "react-router";
import cn from "classnames";
import { api } from "../../api";
import { getRecipeErrorMessage } from "../../configs/errors";
import { applyRecipeUpdate, queryKeys } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import {
  buildIngredientsPayload,
  formatIngredientVariants,
} from "../../utils/ingredients";
import type { IngredientDraft } from "../../utils/ingredients";
import {
  blockViewsFromDrafts,
  blocksDraftsFromRecipe,
  buildRecipeBlocksPayload,
} from "../../utils/recipe-blocks";
import { Button } from "../button";
import { Container } from "../container";
import { FileInput } from "../file-input";
import { Form } from "../form";
import { Input } from "../input";
import { Main } from "../main";
import { Title } from "../title";
import { UserContext } from "../../contexts";
import { BlocksEditor } from "./blocks-editor";
import { IngredientsSection } from "./ingredients-section";
import { PreviewOverlay } from "./preview-overlay";
import { TagsSection } from "./tags-section";
import { FORM_TITLES } from "./shared";
import type { RecipeFormMode } from "./shared";
import { useBlocks } from "./use-blocks";
import { useIngredients } from "./use-ingredients";
import { useTags } from "./use-tags";
import { validateForm } from "./validation";
import type { FormValidation, ValidationHint } from "./validation";
import styles from "../../pages/recipe.module.scss";

export { MAX_RECIPE_TAGS } from "./shared";
export type { RecipeFormMode } from "./shared";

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

  const [recipeName, setRecipeName] = useState("");
  const navigate = useNavigate();
  const [recipeTime, setRecipeTime] = useState("");
  const [recipeFile, setRecipeFile] = useState<File | string | null>(null);
  const [loading, setLoading] = useState(isEdit);
  const [submitError, setSubmitError] = useState({ submitError: "" });

  // Блоковый редактор: открытый предпросмотр
  const [previewOpen, setPreviewOpen] = useState(false);

  // Валидация: скролл к незаполненному месту + акцентная подсветка на 2 с;
  // текст подсказки живёт у якоря, пока пользователь не изменит поле/блок.
  const [highlightAnchor, setHighlightAnchor] = useState<string | null>(null);
  const [validationHint, setValidationHint] = useState<ValidationHint | null>(
    null,
  );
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

  const {
    ingredientValue,
    recipeIngredients,
    setRecipeIngredients,
    visibleIngredients,
    knownUnits,
    showIngredients,
    ingredientError,
    setIngredientError,
    isCreatingIngredient,
    newIngredientUnit,
    ingredientSelection,
    createIngredientPending,
    canCreateIngredient,
    selectIngredient,
    handleIngredientNameChange,
    handleIngredientNameFocus,
    handleIngredientAmountChange,
    addIngredientWithError,
    handleNewIngredientUnitChange,
    handleCreateIngredient,
    cancelIngredientCreation,
    offerIngredientCreation,
    toggleIngredientSelection,
    handleMergeAlternatives,
    handleUngroupAlternatives,
    handleRemoveIngredient,
    cancelIngredientSelection,
    variationGroups,
  } = useIngredients({
    isEdit,
    onInteraction: clearValidationFeedback,
  });
  const {
    tags,
    setTags,
    tagSearch,
    tagError,
    duplicateTagId,
    view,
    handleSearchChange,
    handleSearchFocus,
    addTagFromSearch,
    selectExistingTag,
    handleRemoveTag,
  } = useTags({ onInteraction: clearValidationFeedback });
  const {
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
  } = useBlocks({
    onInteraction: clearValidationFeedback,
    createdPreviewUrlsRef,
  });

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
  }, [
    isEdit,
    tags,
    loading,
    recipeId,
    navigate,
    setRecipeIngredients,
    setBlocks,
    setTags,
  ]);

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

  // Гасим подсветку при размонтировании формы.
  useEffect(() => {
    const timerRef = highlightTimerRef;
    return () => {
      if (timerRef.current !== null) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
    };
  }, []);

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
    const validation = validateForm({
      recipeName,
      tags,
      recipeIngredients,
      recipeTime,
      recipeFile,
      blocks,
    });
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
    const validation = validateForm({
      recipeName,
      tags,
      recipeIngredients,
      recipeTime,
      recipeFile,
      blocks,
    });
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
  const variationGroupList = variationGroups();
  const previewGroupLines = variationGroupList.map((group) =>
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
          <TagsSection
            anchorRef={tagsAnchorRef}
            highlight={highlightAnchor === "tags"}
            hint={
              validationHint?.anchor === "tags" ? validationHint.message : null
            }
            view={view}
            tagSearch={tagSearch}
            tagError={tagError}
            duplicateTagId={duplicateTagId}
            onSearchChange={handleSearchChange}
            onSearchFocus={handleSearchFocus}
            onSearchEnter={addTagFromSearch}
            onAddClick={addTagFromSearch}
            onSelectTag={selectExistingTag}
            onAddNewTag={addTagFromSearch}
            onRemoveTag={handleRemoveTag}
          />
          <IngredientsSection
            anchorRef={ingredientsAnchorRef}
            highlight={highlightAnchor === "ingredients"}
            hint={
              validationHint?.anchor === "ingredients"
                ? validationHint.message
                : null
            }
            mode={mode}
            ingredientValue={ingredientValue}
            visibleIngredients={visibleIngredients}
            knownUnits={knownUnits}
            showIngredients={showIngredients}
            recipeIngredients={recipeIngredients}
            ingredientSelection={ingredientSelection}
            ingredientError={ingredientError}
            isCreatingIngredient={isCreatingIngredient}
            newIngredientUnit={newIngredientUnit}
            createIngredientPending={createIngredientPending}
            canCreateIngredient={canCreateIngredient}
            onNameChange={handleIngredientNameChange}
            onNameFocus={handleIngredientNameFocus}
            onAmountChange={handleIngredientAmountChange}
            onAmountEnter={addIngredientWithError}
            onSelectIngredient={selectIngredient}
            onAddIngredient={addIngredientWithError}
            onOfferCreate={offerIngredientCreation}
            onCreate={handleCreateIngredient}
            onCancelCreate={cancelIngredientCreation}
            onUnitChange={handleNewIngredientUnitChange}
            onToggleSelection={toggleIngredientSelection}
            onMerge={handleMergeAlternatives}
            onUngroup={handleUngroupAlternatives}
            onCancelSelection={cancelIngredientSelection}
            onRemove={handleRemoveIngredient}
            variationGroups={variationGroupList}
          />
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
                  handleIngredientAmountChange(event.target.value);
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
          <BlocksEditor
            anchorRef={blocksAnchorRef}
            highlight={highlightAnchor === "blocks"}
            highlightAnchor={highlightAnchor}
            validationHint={validationHint}
            blocks={blocks}
            blocksError={blocksError}
            blockAnchorsRef={blockAnchorsRef}
            onAddBlock={handleAddBlock}
            onMoveBlock={handleMoveBlock}
            onRemoveBlock={handleRemoveBlock}
            onPatchBlock={patchBlock}
            onBlockFileChange={handleBlockFileChange}
            onGalleryFilesChange={handleGalleryFilesChange}
            onRemoveGalleryEntry={handleRemoveGalleryEntry}
          />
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
        <PreviewOverlay
          coverPreviewUrl={coverPreviewUrl}
          recipeName={recipeName}
          author={previewAuthor}
          tags={selectedTags}
          cookingTime={Number(recipeTime)}
          ingredientLines={[...previewSoloLines, ...previewGroupLines]}
          blocks={blockViewsFromDrafts(blocks)}
          onPublish={handlePublishFromPreview}
          onClose={() => {
            setPreviewOpen(false);
          }}
        />
      )}
    </Main>
  );
}

export default RecipeForm;
