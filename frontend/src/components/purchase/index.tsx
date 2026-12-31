import cn from "classnames";
import { useState } from "react";
import type { ReactElement } from "react";
import { Icons } from "../icons";
import { LinkComponent } from "../link";
import { Popup } from "../popup";
import type { RecipeIngredientDetailOut } from "../../api";
import { formatIngredientVariants } from "../../utils/ingredients";
import styles from "../card.module.scss";

export interface PurchaseProps {
  id: number;
  image?: string | undefined;
  name?: string | undefined;
  cooking_time?: number | undefined;
  is_in_shopping_cart?: boolean | undefined;
  ingredients?: readonly RecipeIngredientDetailOut[] | undefined;
  handleRemoveFromCart: (args: {
    id: number;
    toAdd: boolean;
    callback?: () => void;
  }) => void;
  updateOrders: (add: boolean) => void;
}

export function Purchase({
  image,
  name,
  cooking_time,
  id,
  handleRemoveFromCart,
  is_in_shopping_cart,
  updateOrders,
  ingredients,
}: PurchaseProps): ReactElement | null {
  const [expanded, setExpanded] = useState(false);
  const [toDelete, setToDelete] = useState(false);
  if (!is_in_shopping_cart) {
    return null;
  }

  return (
    <li className={styles.purchase}>
      {toDelete && (
        <Popup
          title="Вы уверены, что хотите удалить рецепт?"
          onSubmit={() => {
            handleRemoveFromCart({
              id,
              toAdd: false,
              callback: () => {
                updateOrders(false);
                setToDelete(false);
              },
            });
          }}
          onClose={() => {
            setToDelete(false);
          }}
        />
      )}
      <div className={styles.purchaseBody}>
        <div className={styles.purchaseContent}>
          <div
            className={styles.purchaseImage}
            style={{
              backgroundImage: `url(${image ?? ""})`,
            }}
          />
          <h3 className={styles.purchaseTitle}>
            <LinkComponent
              className={styles.recipeLink}
              title={name}
              href={`/recipes/${String(id)}`}
            />
            <div
              className={cn(styles.purchaseExpandButton, {
                [styles.purchaseExpandButtonExpanded]: expanded,
              })}
              onClick={() => {
                setExpanded(!expanded);
              }}
            >
              <Icons.ArrowExpand />
            </div>
          </h3>
          <p className={styles.purchaseText}>{cooking_time} мин.</p>
        </div>
        <a
          href="#"
          className={styles.purchaseDelete}
          aria-label="Удалить из списка покупок"
          onClick={(event) => {
            event.preventDefault();
            setToDelete(true);
          }}
        >
          <Icons.ReceiptDelete />
        </a>
      </div>
      {expanded && ingredients && ingredients.length > 0 && (
        <ul className={styles.purchaseIngredients}>
          {ingredients.map((ingredient) => {
            // Вариации ("или то, или то") показываем одной строкой через "или".
            const hasAlternatives = ingredient.alternatives.length > 0;
            return (
              <li key={ingredient.id}>
                {hasAlternatives
                  ? formatIngredientVariants(ingredient)
                  : ingredient.name}
              </li>
            );
          })}
        </ul>
      )}
    </li>
  );
}

export default Purchase;
