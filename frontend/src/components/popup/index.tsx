import type { ReactElement, ReactNode } from "react";
import { Button } from "../button";
import { Icons } from "../icons";
import styles from "./popup.module.scss";

export interface PopupProps {
  title: ReactNode;
  onSubmit?: (() => void) | undefined;
  onClose?: (() => void) | undefined;
}

export function Popup({ title, onSubmit, onClose }: PopupProps): ReactElement {
  return (
    <div
      className={styles.popup}
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose?.();
        }
      }}
    >
      <div className={styles.popup__content}>
        <div className={styles.popup__close} onClick={onClose}>
          <Icons.PopupClose />
        </div>
        <h3 className={styles.popup__title}>{title}</h3>
        {onSubmit && (
          <div className={styles.popup__buttons}>
            <Button className={styles.popup__button} clickHandler={onSubmit}>
              Да
            </Button>
            <Button clickHandler={onClose} className={styles.popup__button}>
              Нет
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}

export default Popup;
