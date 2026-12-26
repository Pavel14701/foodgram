import type {
  IngredientAlternativeOut,
  RecipeIngredientPayload,
} from "../api";

/**
 * Хелперы вариаций ингредиентов («или то, или то»): сборка payload с группами,
 * объединение/разгруппировка позиций в форме и форматирование для показа.
 *
 * Контракт: в payload рецепта у взаимозаменяемых ингредиентов одинаковая
 * `group` (uuid-строка); в детальном ответе сгруппированная позиция приходит
 * один раз со списком `alternatives`.
 */

/** Позиция ингредиента в форме (черновик) с опциональной группой вариации. */
export interface IngredientDraft {
  id: number;
  name: string;
  amount: number | string;
  measurement_unit: string;
  /** Одинаковая uuid-строка у 2+ позиций = взаимозаменяемые. */
  group?: string;
}

/** Позиция для показа: ингредиент ответа API с возможными альтернативами. */
export interface IngredientWithAlternatives {
  name: string;
  measurement_unit: string;
  amount: number;
  alternatives?: IngredientAlternativeOut[];
}

/** Payload рецепта: `group` проставляется только у сгруппированных позиций. */
export function buildIngredientsPayload(
  drafts: readonly IngredientDraft[],
): RecipeIngredientPayload[] {
  return drafts.map((draft) => {
    const payload: RecipeIngredientPayload = {
      id: draft.id,
      amount: Number(draft.amount),
    };
    if (draft.group !== undefined) {
      payload.group = draft.group;
    }
    return payload;
  });
}

/**
 * Объединяет выбранные позиции в одну вариацию: проставляет всем им общую
 * `group` (uuid по умолчанию). Менее двух выбранных — массив возвращается
 * без изменений по смыслу (копия).
 */
export function mergeAsAlternatives(
  drafts: readonly IngredientDraft[],
  selectedIds: readonly number[],
  generateGroup: () => string = defaultGenerateGroup,
): IngredientDraft[] {
  if (selectedIds.length < 2) {
    return [...drafts];
  }
  const group = generateGroup();
  return drafts.map((draft) =>
    selectedIds.includes(draft.id) ? { ...draft, group } : draft,
  );
}

/**
 * Разгруппировка: без `selectedIds` разгруппировывает все позиции,
 * с ними — только выбранные. Соседние позиции той же группы остаются как были.
 */
export function ungroupAlternatives(
  drafts: readonly IngredientDraft[],
  selectedIds?: readonly number[],
): IngredientDraft[] {
  return drafts.map((draft) => {
    const shouldUngroup =
      selectedIds === undefined || selectedIds.includes(draft.id);
    if (!shouldUngroup || draft.group === undefined) {
      return draft;
    }
    return withoutGroup(draft);
  });
}

/** Убирает `group` у позиций, чья группа осталась меньше двух участников. */
export function pruneSoloGroups(
  drafts: readonly IngredientDraft[],
): IngredientDraft[] {
  const groupCounts = new Map<string, number>();
  for (const draft of drafts) {
    if (draft.group === undefined) continue;
    groupCounts.set(draft.group, (groupCounts.get(draft.group) ?? 0) + 1);
  }
  return drafts.map((draft) =>
    draft.group !== undefined && (groupCounts.get(draft.group) ?? 0) < 2
      ? withoutGroup(draft)
      : draft,
  );
}

function withoutGroup(draft: IngredientDraft): IngredientDraft {
  // exactOptionalPropertyTypes: группу снимаем копированием без поля.
  return {
    id: draft.id,
    name: draft.name,
    amount: draft.amount,
    measurement_unit: draft.measurement_unit,
  };
}

function defaultGenerateGroup(): string {
  return crypto.randomUUID();
}

/** «Сливки 200 мл или Сметана 200 г» — позиция с альтернативами одной строкой. */
export function formatIngredientVariants(
  ingredient: IngredientWithAlternatives,
): string {
  const variants = [
    formatVariant(ingredient),
    ...(ingredient.alternatives ?? []).map(formatVariant),
  ];
  return variants.join(" или ");
}

function formatVariant(variant: IngredientWithAlternatives): string {
  return `${variant.name} ${String(variant.amount)} ${variant.measurement_unit}`;
}
