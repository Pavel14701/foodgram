import type { ReactElement } from "react";
import styles from "../form.module.scss";

export interface IngredientSearchItem {
  id: number;
  name: string;
  measurement_unit: string;
}

export interface IngredientsSearchProps {
  ingredients: readonly IngredientSearchItem[];
  onClick: (ingredient: IngredientSearchItem) => void;
}

export function IngredientsSearch({
  ingredients,
  onClick,
}: IngredientsSearchProps): ReactElement {
  return (
    <div className={styles.container}>
      {ingredients.map(({ name, id, measurement_unit }) => {
        return (
          <div
            key={id}
            onClick={() => {
              onClick({ id, name, measurement_unit });
            }}
          >
            {name}
          </div>
        );
      })}
    </div>
  );
}

export default IngredientsSearch;
