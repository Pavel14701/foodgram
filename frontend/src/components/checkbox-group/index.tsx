import cn from "classnames";
import type { ReactElement, ReactNode } from "react";
import { Checkbox } from "../checkbox";
import styles from "../form.module.scss";

export interface CheckboxItem {
  id: number | string;
  name: string;
  value: boolean;
  color?: string | undefined;
}

export interface CheckboxGroupProps {
  label?: ReactNode;
  values?: readonly CheckboxItem[];
  handleChange: (id: number | string) => void;
  className?: string | undefined;
  labelClassName?: string | undefined;
  tagsClassName?: string | undefined;
  checkboxClassName?: string | undefined;
  emptyText?: string | undefined;
}

export function CheckboxGroup({
  label,
  values = [],
  handleChange,
  className,
  labelClassName,
  tagsClassName,
  checkboxClassName,
  emptyText,
}: CheckboxGroupProps): ReactElement {
  return (
    <div className={cn(styles.checkboxGroup, className)}>
      {label && (
        <div className={cn(styles.label, labelClassName)}>{label}</div>
      )}
      <div className={cn(styles.checkboxGroupItems, tagsClassName)}>
        {values.length === 0 && emptyText && (
          <div className={styles.noValues}>{emptyText}</div>
        )}
        {values.map((entry) => {
          return (
            <Checkbox
              key={entry.id}
              id={entry.id}
              value={entry.value}
              name={entry.name}
              color={entry.color}
              onChange={handleChange}
              className={checkboxClassName}
            />
          );
        })}
      </div>
    </div>
  );
}

export default CheckboxGroup;
