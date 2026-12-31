import cn from "classnames";
import type {
  ChangeEventHandler,
  FocusEventHandler,
  InputHTMLAttributes,
  KeyboardEventHandler,
  ReactElement,
  ReactNode,
} from "react";
import styles from "../form.module.scss";

export interface InputProps extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  | "name"
  | "type"
  | "placeholder"
  | "required"
  | "value"
  | "onChange"
  | "onFocus"
  | "onKeyDown"
  | "className"
> {
  name?: string | undefined;
  type?: string | undefined;
  placeholder?: string | undefined;
  required?: boolean | undefined;
  isAuth?: boolean | undefined;
  error?: Record<string, string | undefined> | undefined;
  submitError?: { submitError: string } | undefined;
  label?: ReactNode;
  className?: string | undefined;
  inputClassName?: string | undefined;
  labelClassName?: string | undefined;
  onChange: ChangeEventHandler<HTMLInputElement>;
  onFocus?: FocusEventHandler<HTMLInputElement> | undefined;
  onKeyDown?: KeyboardEventHandler<HTMLInputElement> | undefined;
  value?: string | undefined;
}

export function Input({
  onChange,
  placeholder,
  label,
  type = "text",
  inputClassName,
  labelClassName,
  className,
  name,
  required,
  onFocus,
  onBlur,
  isAuth,
  error,
  submitError,
  // Без пропа value инпут остаётся неконтролируемым (как в легаси) -
  // работает нативная HTML5-валидация и пользовательский ввод.
  value: fieldValue,
  ...rest
}: InputProps): ReactElement {
  const fieldError = name === undefined ? undefined : error?.[name];
  const errorText =
    fieldError !== undefined && fieldError !== ""
      ? fieldError
      : submitError?.submitError;
  // Доступное имя: без видимой метки подписью поля служит placeholder
  // (явный aria-label из пропсов всегда сильнее - он приходит в rest).
  const fallbackAriaLabel = label ? undefined : placeholder;

  return (
    <div className={cn(styles.input, className)}>
      <label className={cn(styles.inputLabel, { [styles.auth]: isAuth })}>
        {label && (
          <div className={cn(styles.inputLabelText, labelClassName)}>
            {label}
          </div>
        )}
        <input
          type={type}
          placeholder={placeholder}
          required={required}
          name={name}
          aria-label={fallbackAriaLabel}
          className={cn(styles.inputField, inputClassName, {
            [styles.inputError]: Boolean(errorText),
          })}
          onChange={onChange}
          onFocus={onFocus}
          value={fieldValue}
          onBlur={onBlur}
          {...rest}
        />
        {errorText && (
          <div className={styles.errorBox} role="alert">
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="15"
              height="14"
              viewBox="0 0 15 14"
              fill="none"
            >
              <g clipPath="url(#clip0_101_848)">
                <circle cx="7.5" cy="7" r="7" fill="#FF3B30" />
                <path
                  d="M5.85008 5.35011L7.5 7.00003M7.5 7.00003L9.14992 8.64994M7.5 7.00003L5.85008 8.64994M7.5 7.00003L9.14992 5.35011"
                  stroke="white"
                  strokeWidth="1.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </g>
              <defs>
                <clipPath id="clip0_101_848">
                  <rect
                    width="14"
                    height="14"
                    fill="white"
                    transform="translate(0.5)"
                  />
                </clipPath>
              </defs>
            </svg>
            <p className={styles.error}>{errorText}</p>
          </div>
        )}
      </label>
    </div>
  );
}

export default Input;
