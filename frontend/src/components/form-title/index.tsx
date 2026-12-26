import cn from "classnames";
import type { ReactElement, ReactNode, SyntheticEvent } from "react";
import styles from "../form.module.scss";

export interface FormTitleProps {
  loggedIn?: boolean | null | undefined;
  children?: ReactNode;
  className?: string | undefined;
  onSubmit?: ((event: SyntheticEvent<HTMLHeadingElement>) => void) | undefined;
}

export function FormTitle({
  children,
  className,
  onSubmit,
}: FormTitleProps): ReactElement {
  return (
    <h2 className={cn(styles.formTitle, className)} onSubmit={onSubmit}>
      {children}
    </h2>
  );
}

export default FormTitle;
