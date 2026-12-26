import cn from "classnames";
import type { ReactElement } from "react";
import styles from "../card.module.scss";

export interface TagProps {
  name: string;
  className?: string | undefined;
}

export function Tag({ name, className }: TagProps): ReactElement {
  return <div className={cn(styles.tag, className)}>{name}</div>;
}

export default Tag;
