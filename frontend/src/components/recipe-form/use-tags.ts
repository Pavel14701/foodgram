import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { api } from "../../api";
import { getErrorMessage } from "../../configs/errors";
import { MAX_RECIPE_TAGS } from "./shared";
import type { TagWithValue } from "./shared";

/** Производные величины раздела тегов: чистая функция от состояния. */
export interface TagsView {
  selectedTagsCount: number;
  tagsAtLimit: boolean;
  selectedTagChips: TagWithValue[];
  matchingTags: TagWithValue[];
  canOfferNewTag: boolean;
  showTagDropdown: boolean;
}

export function deriveTagsView(
  tags: readonly TagWithValue[],
  tagSearch: string,
  showTagOptions: boolean,
): TagsView {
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
  return {
    selectedTagsCount,
    tagsAtLimit,
    selectedTagChips,
    matchingTags,
    canOfferNewTag,
    showTagDropdown,
  };
}

interface UseTagsOptions {
  /** Любое изменение полей гасит подсказку валидации. */
  onInteraction: () => void;
}

export interface UseTagsResult {
  tags: TagWithValue[];
  setTags: Dispatch<SetStateAction<TagWithValue[]>>;
  tagSearch: string;
  tagError: string;
  duplicateTagId: number | null;
  view: TagsView;
  handleSearchChange: (nextValue: string) => void;
  handleSearchFocus: () => void;
  addTagFromSearch: () => void;
  handleTagsChange: (tagId: number | string) => void;
  /** Выбор варианта из дропдауна: выбрать тег и убрать дропдаун. */
  selectExistingTag: (tagId: number | string) => void;
  /** Снятие выбранного тега крестиком на чипе. */
  handleRemoveTag: (tagId: number) => void;
}

export function useTags({ onInteraction }: UseTagsOptions): UseTagsResult {
  const [tags, setTags] = useState<TagWithValue[]>([]);
  // Поиск тегов (чипсы-пресеты убраны) + лимит MAX_RECIPE_TAGS
  const [tagSearch, setTagSearch] = useState("");
  const [showTagOptions, setShowTagOptions] = useState(false);
  const [tagError, setTagError] = useState("");
  const [duplicateTagId, setDuplicateTagId] = useState<number | null>(null);
  const duplicateTagTimerRef = useRef<number | null>(null);

  const view = deriveTagsView(tags, tagSearch, showTagOptions);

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

  const handleTagsChange = (tagId: number | string): void => {
    onInteraction();
    setTags((prevTags) =>
      prevTags.map((tag) =>
        tag.id === tagId ? { ...tag, value: !tag.value } : tag,
      ),
    );
  };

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
    if (view.tagsAtLimit) {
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

  const handleSearchChange = (nextValue: string): void => {
    setTagError("");
    setTagSearch(nextValue);
    setShowTagOptions(true);
  };

  const handleSearchFocus = (): void => {
    setShowTagOptions(true);
  };

  const selectExistingTag = (tagId: number | string): void => {
    handleTagsChange(tagId);
    setTagSearch("");
    setShowTagOptions(false);
  };

  /** Снятие выбранного тега крестиком на чипе. */
  const handleRemoveTag = (tagId: number): void => {
    onInteraction();
    handleTagsChange(tagId);
  };

  // Гасим таймер подсветки дубликата при размонтировании формы.
  useEffect(() => {
    const timerRef = duplicateTagTimerRef;
    return () => {
      if (timerRef.current !== null) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
    };
  }, []);

  return {
    tags,
    setTags,
    tagSearch,
    tagError,
    duplicateTagId,
    view,
    handleSearchChange,
    handleSearchFocus,
    addTagFromSearch,
    handleTagsChange,
    selectExistingTag,
    handleRemoveTag,
  };
}
