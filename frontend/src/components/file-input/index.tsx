import cn from "classnames";
import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, ReactElement } from "react";
import { Button } from "../button";
import { ErrorText } from "../error-text";
import { Icons } from "../icons";
import styles from "../subscription.module.scss";

export interface FileInputProps {
  label?: string | undefined;
  onChange: (file: File | null) => void;
  file?: File | string | null | undefined;
  className?: string | undefined;
  fileSize?: number | undefined;
  fileTypes?: readonly string[] | undefined;
}

export function FileInput({
  label,
  onChange,
  file = null,
  className,
  fileSize,
  fileTypes,
}: FileInputProps): ReactElement {
  const [selectedFile, setSelectedFile] = useState<
    File | string | null | undefined
  >(undefined);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [validationError, setValidationError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  const currentFile = selectedFile !== undefined ? selectedFile : file;
  const currentPreview =
    currentFile instanceof File ? previewUrl : currentFile;

  useEffect(() => {
    return () => {
      if (previewUrl !== null) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const handleFileChange = (nextFile: File): void => {
    if (
      fileSize !== undefined &&
      fileSize > 0 &&
      nextFile.size / 1000 > fileSize
    ) {
      setValidationError(
        `Загрузите файл размером не более ${String(fileSize / 1000)}Мб`,
      );
      return;
    }
    if (fileTypes !== undefined && !fileTypes.includes(nextFile.type)) {
      setValidationError(
        `Загрузите файл одного из типов: ${fileTypes.join(", ")}`,
      );
      return;
    }
    setValidationError("");
    setSelectedFile(nextFile);
    setPreviewUrl(URL.createObjectURL(nextFile));
    onChange(nextFile);
  };

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>): void => {
    const nextFile = event.target.files?.[0] ?? null;
    if (nextFile !== null) {
      handleFileChange(nextFile);
    }
  };

  const handleRemove = (): void => {
    onChange(null);
    setSelectedFile(null);
    setPreviewUrl(null);
    if (fileInput.current !== null) {
      // eslint-disable-next-line id-denylist -- DOM-свойство input.value
      fileInput.current.value = "";
    }
  };

  const hasFile = currentFile !== null && currentFile !== "";

  return (
    <div className={cn(styles.container, className)}>
      {label && <label className={styles.label}>{label}</label>}
      <input
        className={styles.fileInput}
        type="file"
        ref={fileInput}
        onChange={handleInputChange}
      />
      <Button
        clickHandler={() => {
          fileInput.current?.click();
        }}
        className={styles.button}
        type="button"
      >
        Выбрать файл
      </Button>
      {validationError !== "" && <ErrorText>{validationError}</ErrorText>}
      {hasFile && (
        <div
          className={styles.image}
          style={{
            backgroundImage: `url(${currentPreview ?? ""})`,
          }}
          onClick={handleRemove}
        >
          <div className={styles.imageOverlay}>
            <Icons.ReceiptDelete />
          </div>
        </div>
      )}
    </div>
  );
}

export default FileInput;
