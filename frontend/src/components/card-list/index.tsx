import type { ReactElement, ReactNode } from "react";
import styles from "../card.module.scss";

export interface CardListProps {
  children?: ReactNode;
}

export function CardList({ children }: CardListProps): ReactElement {
  return <div className={styles.cardList}>{children}</div>;
}

export default CardList;
