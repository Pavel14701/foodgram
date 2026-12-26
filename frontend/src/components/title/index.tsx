import cn from "classnames";
import type { ReactElement, ReactNode } from "react";
import styles from "../layout.module.scss";

export interface TitleProps {
  title?: ReactNode;
  className?: string | undefined;
}

export function Title({ title, className }: TitleProps): ReactElement {
  return <h1 className={cn(styles.title, className)}>{title}</h1>;
}

export default Title;
