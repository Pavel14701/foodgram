import cn from "classnames";
import type {
  ChangeEvent,
  KeyboardEvent,
  ReactElement,
  RefObject,
} from "react";
import { Icons } from "../icons";
import { IngredientsSearch } from "../ingredients-search";
import { Input } from "../input";
import { formatIngredientVariants } from "../../utils/ingredients";
import type { IngredientDraft } from "../../utils/ingredients";
import styles from "../../pages/recipe.module.scss";
import type { IngredientOut, IngredientValue } from "./shared";

interface IngredientsSectionProps {
  /** Якорь раздела: скролл при валидации и подсветка. */
  anchorRef: RefObject<HTMLDivElement | null>;
  highlight: boolean;
  /** Текст подсказки валидации; null - подсказки нет. */
  hint: string | null;
  ingredientValue: IngredientValue;
  visibleIngredients: IngredientOut[];
  knownUnits: readonly string[];
  showIngredients: boolean;
  recipeIngredients: IngredientDraft[];
  ingredientSelection: readonly number[];
  ingredientError: string;
  isCreatingIngredient: boolean;
  newIngredientUnit: string;
  createIngredientPending: boolean;
  canCreateIngredient: boolean;
  onNameChange: (nextValue: string) => void;
  onNameFocus: () => void;
  onAmountChange: (nextValue: string) => void;
  /** Enter в поле количества: добавить ингредиент. */
  onAmountEnter: () => void;
  /** Клик по подсказке поиска: подставить и закрыть дропдаун. */
  onSelectIngredient: (ingredient: IngredientOut) => void;
  /** Клик по "Добавить ингредиент". */
  onAddIngredient: () => void;
  onOfferCreate: () => void;
  onCreate: () => void;
  onCancelCreate: () => void;
  onUnitChange: (nextValue: string) => void;
  onToggleSelection: (ingredientId: number) => void;
  onMerge: () => void;
  onUngroup: (ingredientId: number) => void;
  onCancelSelection: () => void;
  onRemove: (ingredientId: number) => void;
  /** Группы вариаций для подписей "X или Y". */
  variationGroups: IngredientDraft[][];
}

/** Раздел "Ингредиенты": поиск, количество, инлайн-создание, вариации. */
export function IngredientsSection({
  anchorRef,
  highlight,
  hint,
  ingredientValue,
  visibleIngredients,
  knownUnits,
  showIngredients,
  recipeIngredients,
  ingredientSelection,
  ingredientError,
  isCreatingIngredient,
  newIngredientUnit,
  createIngredientPending,
  canCreateIngredient,
  onNameChange,
  onNameFocus,
  onAmountChange,
  onAmountEnter,
  onSelectIngredient,
  onAddIngredient,
  onOfferCreate,
  onCreate,
  onCancelCreate,
  onUnitChange,
  onToggleSelection,
  onMerge,
  onUngroup,
  onCancelSelection,
  onRemove,
  variationGroups,
}: IngredientsSectionProps): ReactElement {
  return (
    <div
      ref={anchorRef}
      className={cn(styles.section, {
        [styles.validationHighlight]: highlight,
      })}
    >
      <div className={styles.ingredientsInputs}>
        <Input
          label="Ингредиенты"
          className={styles.ingredientsNameInput}
          inputClassName={styles.ingredientsInput}
          placeholder="Начните вводить название"
          onChange={(event: ChangeEvent<HTMLInputElement>) => {
            onNameChange(event.target.value);
          }}
          onFocus={() => {
            onNameFocus();
          }}
          value={ingredientValue.name}
        />
        <div className={styles.ingredientsAmountInputContainer}>
          <p className={styles.amountText}>в количестве </p>
          <Input
            aria-label="Количество ингредиента"
            onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
              if (event.key === "Enter") {
                event.preventDefault();
                onAmountEnter();
              }
            }}
            className={styles.ingredientsAmountInput}
            inputClassName={styles.ingredientsAmountValue}
            onChange={(event: ChangeEvent<HTMLInputElement>) => {
              onAmountChange(event.target.value);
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
              onSelectIngredient(ingredient);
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
                placeholder="г, мл, шт..."
                value={newIngredientUnit}
                list="ingredient-units"
                onChange={(event: ChangeEvent<HTMLInputElement>) => {
                  onUnitChange(event.target.value);
                }}
                onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    onCreate();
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
                  onCreate();
                }}
              >
                {createIngredientPending ? "Создаём..." : "Создать и выбрать"}
              </div>
              <div
                className={styles.customIngredientCancel}
                onClick={() => {
                  onCancelCreate();
                }}
              >
                Отмена
              </div>
            </div>
          ) : (
            <div
              className={styles.customIngredientOffer}
              onClick={() => {
                onOfferCreate();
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
          onAddIngredient();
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
              {/* Разделитель строки одинаков во всех режимах: как на странице рецепта */}
              <span>-</span>{" "}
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
                    onUngroup(ingredient.id);
                  } else {
                    onToggleSelection(ingredient.id);
                  }
                }}
              >
                или
              </span>{" "}
              <span
                className={styles.ingredientsAddedItemRemove}
                onClick={() => {
                  onRemove(ingredient.id);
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
              onMerge();
            }}
          >
            Объединить как альтернативы ({ingredientSelection.length})
          </div>
          <div
            className={styles.variationCancel}
            onClick={() => {
              onCancelSelection();
            }}
          >
            Отмена
          </div>
        </div>
      )}
      {variationGroups.map((group) => (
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
      {hint !== null && (
        <p role="alert" className={styles.validationMessage}>
          {hint}
        </p>
      )}
    </div>
  );
}
