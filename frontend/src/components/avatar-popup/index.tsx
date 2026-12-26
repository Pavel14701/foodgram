import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, MouseEvent, ReactElement } from "react";
import { Button } from "../button";
import { Icons } from "../icons";
import DefaultImage from "../../images/avatar-icon.png";
import styles from "./avatar-popup.module.scss";

export interface AvatarPopupProps {
  onSubmit: () => void;
  onClose?: (() => void) | undefined;
  fileSize?: number | undefined;
  fileTypes?: readonly string[] | undefined;
  onChange: (file: File | null) => void;
  avatar?: string | null | undefined;
  /** Ошибка сохранения на бэкенде (заполняет родитель). */
  error?: string | undefined;
}

export function AvatarPopup({
  onSubmit,
  onClose,
  fileSize = 5,
  fileTypes = ["jpg", "png"],
  onChange,
  avatar,
  error = "",
}: AvatarPopupProps): ReactElement {
  const [previewFile, setPreviewFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [removed, setRemoved] = useState(false);
  const [validationError, setValidationError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    return () => {
      if (previewUrl !== null) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const currentImage =
    previewFile !== null ? previewUrl : removed ? null : avatar;

  const handleFile = (nextFile: File): void => {
    const fileNameArr = nextFile.name.split(".");
    const format = fileNameArr[fileNameArr.length - 1] ?? "";

    if (fileSize > 0 && nextFile.size / (1024 * 1024) > fileSize) {
      setValidationError(
        `Загрузите файл размером не более ${String(fileSize)}Мб`,
      );
      return;
    }
    if (!fileTypes.includes(format)) {
      setValidationError(
        `Загрузите файл одного из типов: ${fileTypes.join(", ")}`,
      );
      return;
    }
    setPreviewFile(nextFile);
    setPreviewUrl(URL.createObjectURL(nextFile));
    setRemoved(false);
    onChange(nextFile);
  };

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>): void => {
    setValidationError("");
    const nextFile = event.target.files?.[0] ?? null;
    if (nextFile !== null) {
      handleFile(nextFile);
    }
  };

  const handleDelete = (): void => {
    setPreviewFile(null);
    setPreviewUrl(null);
    setRemoved(true);
    onChange(null);
    if (fileInput.current !== null) {
      // eslint-disable-next-line id-denylist -- DOM-свойство input.value
      fileInput.current.value = "";
    }
  };

  const handleOverlayClick = (event: MouseEvent<HTMLDivElement>): void => {
    if (event.target === event.currentTarget) {
      onClose?.();
    }
  };

  return (
    <div className={styles.popup} onClick={handleOverlayClick}>
      <div className={styles.popup__content}>
        <div className={styles.popup__close} onClick={onClose}>
          <Icons.PopupClose />
        </div>
        <h3 className={styles.popup__title}>Аватар</h3>
        <div
          className={styles.image}
          style={{
            backgroundImage: `url(${currentImage ?? DefaultImage})`,
          }}
        >
          <div className={styles.imageOverlay}>
            <Button
              className={styles.button_overlay}
              clickHandler={() => {
                fileInput.current?.click();
              }}
            >
              <Icons.AddAvatarIcon />
            </Button>
            {currentImage && (
              <Button
                className={styles.button_overlay}
                clickHandler={handleDelete}
              >
                <Icons.DeleteAvatarIcon />
              </Button>
            )}
          </div>
        </div>
        <input
          className={styles.fileInput}
          type="file"
          ref={fileInput}
          onChange={handleInputChange}
        />
        {(error !== "" || validationError !== "") && (
          <p className={styles.error}>
            {validationError !== "" ? validationError : error}
          </p>
        )}
        <p
          className={styles.info}
        >{`формат ${fileTypes.join("/")}, размер до ${String(fileSize)}мб`}</p>
        <Button clickHandler={onSubmit}>Сохранить</Button>
      </div>
    </div>
  );
}

export default AvatarPopup;
