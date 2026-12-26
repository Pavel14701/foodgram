import cn from "classnames";
import type { ReactElement, ReactNode } from "react";
import styles from "./error-text.module.scss";

export interface ErrorTextProps {
  children: ReactNode;
  className?: string | undefined;
}

export function ErrorText({
  children,
  className,
}: ErrorTextProps): ReactElement {
  return (
    <p className={cn(styles.errorText, className)} role="alert">
      {children}
    </p>
  );
}

export default ErrorText;
