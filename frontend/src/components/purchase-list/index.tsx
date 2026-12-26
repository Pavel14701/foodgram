import type { ReactElement } from "react";
import { Purchase } from "../purchase";
import type { components } from "../../api/generated/types";
import styles from "../card.module.scss";

/** Строки корзины приходят списковым сериалером (RecipeListOut). */
type RecipeListOut = components["schemas"]["RecipeListOut"];

export interface PurchaseListProps {
  orders?: readonly RecipeListOut[] | undefined;
  updateOrders: (add: boolean) => void;
  handleRemoveFromCart: (args: {
    id: number;
    toAdd: boolean;
    callback?: () => void;
  }) => void;
}

export function PurchaseList({
  orders = [],
  updateOrders,
  handleRemoveFromCart,
}: PurchaseListProps): ReactElement {
  return (
    <ul className={styles.purchaseList}>
      {orders.map((order) => (
        <Purchase
          updateOrders={updateOrders}
          handleRemoveFromCart={handleRemoveFromCart}
          key={order.id}
          {...order}
        />
      ))}
    </ul>
  );
}

export default PurchaseList;
