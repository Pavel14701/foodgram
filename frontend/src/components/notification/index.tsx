import cn from "classnames";
import type { HTMLAttributes, ReactElement } from "react";
import { Icons } from "../icons";
import styles from "../popup/popup.module.scss";

export interface NotificationProps extends Omit<
  HTMLAttributes<HTMLDivElement>,
  "children"
> {
  text: string;
  onClose?: (() => void) | undefined;
}

export function Notification({
  text,
  className,
  onClose,
  ...rest
}: NotificationProps): ReactElement {
  return (
    <div className={cn(styles.container, className)} {...rest}>
      <p className={styles.text}>{text}</p>
      {onClose && (
        <button
          className={styles.closeBtn}
          aria-label="Закрыть"
          onClick={onClose}
        >
          <Icons.PopupClose />
        </button>
      )}
    </div>
  );
}

export default Notification;
