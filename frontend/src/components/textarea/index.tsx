import cn from "classnames";
import type {
  ChangeEventHandler,
  ReactElement,
  ReactNode,
  TextareaHTMLAttributes,
} from "react";
import styles from "../form.module.scss";

export interface TextareaProps extends Omit<
  TextareaHTMLAttributes<HTMLTextAreaElement>,
  "value" | "onChange" | "placeholder" | "disabled" | "className"
> {
  label?: ReactNode;
  placeholder?: string | undefined;
  onChange: ChangeEventHandler<HTMLTextAreaElement>;
  disabled?: boolean | undefined;
  textareaClassName?: string | undefined;
  labelClassName?: string | undefined;
  className?: string | undefined;
  value?: string | undefined;
}

export function Textarea({
  onChange,
  placeholder,
  label,
  disabled,
  textareaClassName,
  labelClassName,
  className,
  // Без пропа value — неконтролируемая textarea (как в легаси).
  value: fieldValue,
  ...rest
}: TextareaProps): ReactElement {
  return (
    <div className={cn(styles.textarea, className)}>
      <label className={cn(styles.textareaLabel, labelClassName)}>
        <div className={styles.textareaLabelText}>{label}</div>
        <textarea
          rows={8}
          value={fieldValue}
          placeholder={placeholder}
          disabled={disabled}
          className={cn(styles.textareaField, textareaClassName)}
          onChange={onChange}
          {...rest}
        />
      </label>
    </div>
  );
}

export default Textarea;
