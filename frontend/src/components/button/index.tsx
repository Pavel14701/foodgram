import cn from "classnames";
import type { ReactElement, ReactNode } from "react";
import styles from "./button.module.scss";

type DataProps = Record<`data-${string}`, string | undefined>;

export interface ButtonProps {
  children?: ReactNode;
  modifier?: "style_light" | "style_dark" | "style_none" | undefined;
  href?: string | undefined;
  clickHandler?: (() => void) | undefined;
  className?: string | undefined;
  disabled?: boolean | undefined;
  type?: "button" | "submit" | "reset" | undefined;
}

export function Button({
  children,
  modifier = "style_light",
  href,
  clickHandler,
  className,
  disabled,
  type,
  ...rest
}: ButtonProps & DataProps): ReactElement {
  const classNames = cn(
    styles.button,
    styles[`button_${modifier}`],
    className,
    {
      [styles.button_disabled]: disabled,
    },
  );
  if (href !== undefined) {
    return (
      <a className={classNames} href={href}>
        {children}
      </a>
    );
  }
  return (
    <button
      type={type ?? "button"}
      className={classNames}
      disabled={disabled}
      onClick={() => {
        clickHandler?.();
      }}
      {...rest}
    >
      {children}
    </button>
  );
}

export default Button;
