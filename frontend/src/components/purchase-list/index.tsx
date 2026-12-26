import type { ReactElement } from "react";
import { Purchase } from "../purchase";
import type { components } from "../../api/generated/types";
import styles from "../card.module.scss";

type RecipeOut = components["schemas"]["RecipeOut"];

export interface PurchaseListProps {
  orders?: readonly RecipeOut[] | undefined;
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
