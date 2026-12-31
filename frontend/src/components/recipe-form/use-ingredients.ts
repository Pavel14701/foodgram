import { useMutation } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { api } from "../../api";
import { getErrorMessage } from "../../configs/errors";
import {
  mergeAsAlternatives,
  pruneSoloGroups,
  ungroupAlternatives,
} from "../../utils/ingredients";
import type { IngredientDraft } from "../../utils/ingredients";
import { emptyIngredientValue } from "./shared";
import type { IngredientOut, IngredientValue } from "./shared";

interface UseIngredientsOptions {
  /** В edit-режиме количество требует целых чисел. */
  isEdit: boolean;
  /** Любое изменение полей гасит подсказку валидации. */
  onInteraction: () => void;
}

export interface UseIngredientsResult {
  ingredientValue: IngredientValue;
  recipeIngredients: IngredientDraft[];
  setRecipeIngredients: Dispatch<SetStateAction<IngredientDraft[]>>;
  visibleIngredients: IngredientOut[];
  knownUnits: string[];
  showIngredients: boolean;
  ingredientError: string;
  setIngredientError: Dispatch<SetStateAction<string>>;
  isCreatingIngredient: boolean;
  newIngredientUnit: string;
  ingredientSelection: number[];
  createIngredientPending: boolean;
  canCreateIngredient: boolean;
  /** Клик по подсказке поиска: подставить и закрыть дропдаун. */
  selectIngredient: (ingredient: IngredientOut) => void;
  handleIngredientAutofill: (ingredient: IngredientOut) => void;
  handleIngredientNameChange: (nextValue: string) => void;
  handleIngredientNameFocus: () => void;
  handleIngredientAmountChange: (nextValue: string) => void;
  /** Enter в поле количества и клик по "Добавить ингредиент". */
  addIngredientWithError: () => void;
  handleNewIngredientUnitChange: (nextValue: string) => void;
  handleCreateIngredient: () => void;
  cancelIngredientCreation: () => void;
  offerIngredientCreation: () => void;
  toggleIngredientSelection: (ingredientId: number) => void;
  handleMergeAlternatives: () => void;
  handleUngroupAlternatives: (ingredientId: number) => void;
  handleRemoveIngredient: (ingredientId: number) => void;
  /** "Отмена" в ряду вариаций: сброс выбора. */
  cancelIngredientSelection: () => void;
  /** Группы вариаций для подписи "X или Y". */
  variationGroups: () => IngredientDraft[][];
}

export function useIngredients({
  isEdit,
  onInteraction,
}: UseIngredientsOptions): UseIngredientsResult {
  const [ingredientValue, setIngredientValue] = useState<IngredientValue>(
    emptyIngredientValue,
  );
  const [recipeIngredients, setRecipeIngredients] = useState<
    IngredientDraft[]
  >([]);
  const [ingredients, setIngredients] = useState<IngredientOut[]>([]);
  const [showIngredients, setShowIngredients] = useState(false);
  const [ingredientError, setIngredientError] = useState("");

  // Кастомные ингредиенты (инлайн-создание)
  const [isCreatingIngredient, setIsCreatingIngredient] = useState(false);
  const [newIngredientUnit, setNewIngredientUnit] = useState("");

  // Вариации ингредиентов ("или то, или то")
  const [ingredientSelection, setIngredientSelection] = useState<number[]>([]);

  const visibleIngredients = ingredientValue.name === "" ? [] : ingredients;

  /** Единицы измерения, известные из результатов поиска: для datalist. */
  const knownUnits = Array.from(
    new Set(
      ingredients
        .map((ingredient) => ingredient.measurement_unit)
        .filter((unit) => unit !== ""),
    ),
  );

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

  const addIngredientWithError = (): void => {
    setIngredientError(handleAddIngredient() ?? "");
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

  const selectIngredient = (ingredient: IngredientOut): void => {
    handleIngredientAutofill(ingredient);
    setIngredients([]);
    setShowIngredients(false);
  };

  const handleIngredientNameChange = (nextValue: string): void => {
    onInteraction();
    setIngredientError("");
    setIngredientValue({
      ...ingredientValue,
      name: nextValue,
      // название меняется вручную: прежний выбор сбрасывается
      id: null,
    });
  };

  const handleIngredientNameFocus = (): void => {
    setShowIngredients(true);
  };

  const handleIngredientAmountChange = (nextValue: string): void => {
    onInteraction();
    setIngredientError("");
    setIngredientValue({
      ...ingredientValue,
      amount: nextValue,
    });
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

  const cancelIngredientCreation = (): void => {
    setIsCreatingIngredient(false);
    setNewIngredientUnit("");
  };

  const offerIngredientCreation = (): void => {
    setIsCreatingIngredient(true);
  };

  const handleNewIngredientUnitChange = (nextValue: string): void => {
    setIngredientError("");
    setNewIngredientUnit(nextValue);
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

  const cancelIngredientSelection = (): void => {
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

  return {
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
    createIngredientPending: createIngredientMutation.isPending,
    canCreateIngredient,
    selectIngredient,
    handleIngredientAutofill,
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
  };
}
