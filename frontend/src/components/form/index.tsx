import cn from "classnames";
import type { ReactElement, ReactNode, SyntheticEvent } from "react";
import styles from "../form.module.scss";

export interface FormProps {
  loggedIn?: boolean | null | undefined;
  children?: ReactNode;
  className?: string | undefined;
  onSubmit?: ((event: SyntheticEvent<HTMLFormElement>) => void) | undefined;
}

export function Form({
  children,
  className,
  onSubmit,
}: FormProps): ReactElement {
  return (
    <form className={cn(styles.form, className)} onSubmit={onSubmit}>
      {children}
    </form>
  );
}

export default Form;
