import cn from "classnames";
import type { ReactElement, ReactNode } from "react";
import styles from "../layout.module.scss";

export interface ContainerProps {
  children?: ReactNode;
  className?: string | undefined;
}

export function Container({
  children,
  className,
}: ContainerProps): ReactElement {
  return <div className={cn(styles.container, className)}>{children}</div>;
}

export default Container;
