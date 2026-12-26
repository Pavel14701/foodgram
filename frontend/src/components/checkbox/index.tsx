import cn from "classnames";
import type { ReactElement } from "react";
import styles from "../form.module.scss";

export interface CheckboxProps {
  onChange?: ((id: number | string) => void) | undefined;
  className?: string | undefined;
  color?: string | undefined;
  value?: boolean | undefined;
  name: string;
  id: number | string;
}

export function Checkbox({
  onChange,
  className,
  value: checked = false,
  name,
  id,
}: CheckboxProps): ReactElement {
  const clickHandler = (): void => {
    onChange?.(id);
  };
  const classNames = cn(styles["checkbox-container"], className, {
    [styles.checkbox_active]: checked,
  });

  return (
    <div className={classNames} onClick={clickHandler}>
      {name}
    </div>
  );
}

export default Checkbox;
