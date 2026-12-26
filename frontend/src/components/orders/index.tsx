import type { ReactElement } from "react";
import { Icons } from "../icons";
import styles from "../account/account.module.scss";

export interface OrdersProps {
  orders: number;
}

export function Orders({ orders }: OrdersProps): ReactElement | null {
  if (orders === 0) {
    return null;
  }
  return (
    <div className={styles.orders}>
      <Icons.Cart />
      <span className={styles.ordersCounter}>{orders}</span>
    </div>
  );
}

export default Orders;
