import { describe, expect, it } from "vitest";
import {
  buildIngredientsPayload,
  formatIngredientVariants,
  mergeAsAlternatives,
  pruneSoloGroups,
  ungroupAlternatives,
} from "./ingredients";
import type { IngredientDraft } from "./ingredients";

const cream: IngredientDraft = {
  id: 1,
  name: "Сливки",
  amount: 200,
  measurement_unit: "мл",
};
const sourCream: IngredientDraft = {
  id: 2,
  name: "Сметана",
  amount: 200,
  measurement_unit: "г",
};
const flour: IngredientDraft = {
  id: 3,
  name: "Мука",
  amount: "300",
  measurement_unit: "г",
};

describe("buildIngredientsPayload", () => {
  it("без группы — только id и amount (строка приводится к числу)", () => {
    expect(buildIngredientsPayload([flour])).toEqual([{ id: 3, amount: 300 }]);
  });

  it("group попадает в payload только у сгруппированных позиций", () => {
    const grouped: IngredientDraft[] = [
      { ...cream, group: "uuid-a" },
      { ...sourCream, group: "uuid-a" },
      flour,
    ];
    expect(buildIngredientsPayload(grouped)).toEqual([
      { id: 1, amount: 200, group: "uuid-a" },
      { id: 2, amount: 200, group: "uuid-a" },
      { id: 3, amount: 300 },
    ]);
  });
});

describe("mergeAsAlternatives (группировка вариаций)", () => {
  it("две выбранные позиции получают одну новую group", () => {
    const merged = mergeAsAlternatives(
      [cream, sourCream, flour],
      [1, 2],
      () => "generated-uuid",
    );
    expect(merged[0]?.group).toBe("generated-uuid");
    expect(merged[1]?.group).toBe("generated-uuid");
    // третья позиция не затронута
    expect(merged[2]?.group).toBeUndefined();
    // исходный массив не мутируется
    expect(cream.group).toBeUndefined();
  });

  it("меньше двух выбранных — группы не появляются", () => {
    const mergedOne = mergeAsAlternatives([cream, sourCream], [1], () => "x");
    expect(mergedOne[0]?.group).toBeUndefined();
    const mergedNone = mergeAsAlternatives([cream, sourCream], [], () => "x");
    expect(mergedNone.every((draft) => draft.group === undefined)).toBe(true);
  });

  it("объединение с уже сгруппированной позицией перезаписывает её группу", () => {
    const withGroups: IngredientDraft[] = [
      { ...cream, group: "old" },
      { ...sourCream, group: "old" },
      { ...flour, group: "other" },
    ];
    const merged = mergeAsAlternatives(withGroups, [1, 3], () => "fresh");
    expect(merged[0]?.group).toBe("fresh");
    expect(merged[2]?.group).toBe("fresh");
    // второй участник прежней группы сохранил свою group
    expect(merged[1]?.group).toBe("old");
  });
});

describe("ungroupAlternatives / pruneSoloGroups", () => {
  it("разгруппировка выбранных снимает group только у них", () => {
    const grouped: IngredientDraft[] = [
      { ...cream, group: "uuid-a" },
      { ...sourCream, group: "uuid-a" },
      { ...flour, group: "uuid-b" },
    ];
    const ungrouped = ungroupAlternatives(grouped, [1, 2]);
    expect(ungrouped[0]?.group).toBeUndefined();
    expect(ungrouped[1]?.group).toBeUndefined();
    expect(ungrouped[2]?.group).toBe("uuid-b");
  });

  it("pruneSoloGroups убирает group у одиночек (например, после удаления участника)", () => {
    const afterRemoval: IngredientDraft[] = [
      { ...cream, group: "uuid-a" },
      flour,
    ];
    expect(pruneSoloGroups(afterRemoval)).toEqual([cream, flour]);
  });

  it("pruneSoloGroups не трогает полные группы", () => {
    const full: IngredientDraft[] = [
      { ...cream, group: "uuid-a" },
      { ...sourCream, group: "uuid-a" },
    ];
    const pruned = pruneSoloGroups(full);
    expect(pruned[0]?.group).toBe("uuid-a");
    expect(pruned[1]?.group).toBe("uuid-a");
  });
});

describe("formatIngredientVariants («или»)", () => {
  it("вариация — «Сливки 200 мл или Сметана 200 г»", () => {
    expect(
      formatIngredientVariants({
        name: "Сливки",
        measurement_unit: "мл",
        amount: 200,
        alternatives: [
          { id: 2, name: "Сметана", measurement_unit: "г", amount: 200 },
        ],
      }),
    ).toBe("Сливки 200 мл или Сметана 200 г");
  });

  it("без альтернатив — одна позиция", () => {
    expect(
      formatIngredientVariants({
        name: "Соль",
        measurement_unit: "г",
        amount: 5,
      }),
    ).toBe("Соль 5 г");
  });

  it("три участника вариации — через «или»", () => {
    expect(
      formatIngredientVariants({
        name: "Молоко",
        measurement_unit: "мл",
        amount: 100,
        alternatives: [
          { id: 2, name: "Кефир", measurement_unit: "мл", amount: 100 },
          { id: 3, name: "Ряженка", measurement_unit: "мл", amount: 100 },
        ],
      }),
    ).toBe("Молоко 100 мл или Кефир 100 мл или Ряженка 100 мл");
  });
});
