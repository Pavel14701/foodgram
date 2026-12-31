import cn from "classnames";
import type { ChangeEvent, ReactElement } from "react";
import {
  GALLERY_LAYOUT_LABELS,
  GALLERY_LAYOUT_OPTIONS,
  GALLERY_LAYOUT_TITLES,
  IMAGE_LAYOUT_LABELS,
  IMAGE_LAYOUT_OPTIONS,
  IMAGE_LAYOUT_TITLES,
  isHttpsUrl,
} from "../../utils/recipe-blocks";
import type { RecipeBlockDraft } from "../../utils/recipe-blocks";
import { Icons } from "../icons";
import { Input } from "../input";
import { RecipeTextEditor } from "../recipe-text-editor";
import styles from "../../pages/recipe.module.scss";
import { IMAGE_ACCEPT, VIDEO_ACCEPT } from "./shared";
import { galleryErrorLines } from "./use-blocks";

interface BlockBodyProps {
  /** Черновик блока: содержимое зависит от kind. */
  block: RecipeBlockDraft;
  /** Первый текст-блок получает плейсхолдер приглашения, остальные - "Ещё раздел". */
  isFirstText: boolean;
  /** Патч черновика своего блока. */
  onPatch: (patch: Partial<RecipeBlockDraft>) => void;
  /** Выбор файла (фото-блок; видео-блок с source="file"). */
  onFileChange: (
    isVideo: boolean,
    event: ChangeEvent<HTMLInputElement>,
  ) => void;
  /** Мультивыбор фото в галерею. */
  onGalleryFilesChange: (event: ChangeEvent<HTMLInputElement>) => void;
  /** Удаление фото из галереи. */
  onRemoveGalleryEntry: (entryLocalId: string) => void;
}

/** Тело блока по его виду: текст, фото, видео (файл/ссылка), галерея. */
export function BlockBody({
  block,
  isFirstText,
  onPatch,
  onFileChange,
  onGalleryFilesChange,
  onRemoveGalleryEntry,
}: BlockBodyProps): ReactElement {
  return (
    <div className={styles.blockBody}>
      {block.kind === "text" && (
        <RecipeTextEditor
          initialMarkdown={block.text}
          placeholder={isFirstText ? "Расскажите рецепт..." : "Ещё раздел..."}
          onChange={(markdown) => {
            onPatch({ text: markdown });
          }}
        />
      )}
      {block.kind === "image" && (
        <>
          <div className={styles.blockFileRow}>
            <label className={styles.blockFileButton}>
              {block.previewUrl !== null ? "Заменить фото" : "Прикрепить фото"}
              <input
                type="file"
                accept={IMAGE_ACCEPT.join(",")}
                className={styles.blockFileInput}
                onChange={(event) => {
                  onFileChange(false, event);
                }}
              />
            </label>
            {block.status === "uploading" && (
              <span className={styles.blockProgress}>
                загрузка {String(block.progress)}%
              </span>
            )}
            {block.status === "error" && (
              <span className={styles.blockErrorText}>
                {block.errorMessage}
              </span>
            )}
            {block.status === "done" && block.title !== "" && (
              <span className={styles.blockFileTitle}>{block.title}</span>
            )}
          </div>
          {block.previewUrl !== null && (
            <>
              <div className={styles.blockPreviewWrap}>
                <img
                  src={block.previewUrl}
                  alt={block.title}
                  className={cn(styles.blockPreviewImage, {
                    [styles.blockPreviewImageWide]: block.layout === "wide",
                  })}
                />
              </div>
              {/* Разметка переключается после загрузки фото */}
              <div
                className={styles.blockLayoutToggle}
                role="group"
                aria-label="Разметка фото"
              >
                {IMAGE_LAYOUT_OPTIONS.map((layout) => (
                  <button
                    key={layout}
                    type="button"
                    title={IMAGE_LAYOUT_TITLES[layout]}
                    aria-pressed={block.layout === layout}
                    className={cn(styles.blockLayoutOption, {
                      [styles.blockLayoutOptionActive]:
                        block.layout === layout,
                    })}
                    onClick={() => {
                      onPatch({ layout });
                    }}
                  >
                    {IMAGE_LAYOUT_LABELS[layout]}
                  </button>
                ))}
              </div>
            </>
          )}
        </>
      )}
      {block.kind === "video" && (
        <>
          <div className={styles.blockVideoToggle}>
            <button
              type="button"
              className={cn(styles.blockVideoOption, {
                [styles.blockVideoOptionActive]: block.source === "file",
              })}
              onClick={() => {
                onPatch({ source: "file" });
              }}
            >
              Файл
            </button>
            <button
              type="button"
              aria-label="Видео: ссылка"
              className={cn(styles.blockVideoOption, {
                [styles.blockVideoOptionActive]: block.source === "link",
              })}
              onClick={() => {
                onPatch({ source: "link" });
              }}
            >
              Ссылка
            </button>
          </div>
          {block.source === "file" && (
            <>
              <div className={styles.blockFileRow}>
                <label className={styles.blockFileButton}>
                  {block.file !== null ? "Заменить видео" : "Выбрать видео"}
                  <input
                    type="file"
                    accept={VIDEO_ACCEPT.join(",")}
                    className={styles.blockFileInput}
                    onChange={(event) => {
                      onFileChange(true, event);
                    }}
                  />
                </label>
                {block.status === "uploading" && (
                  <span className={styles.blockProgress}>
                    загрузка {String(block.progress)}%
                  </span>
                )}
                {block.status === "error" && (
                  <span className={styles.blockErrorText}>
                    {block.errorMessage}
                  </span>
                )}
                {block.status === "done" && block.title !== "" && (
                  <span className={styles.blockFileTitle}>{block.title}</span>
                )}
              </div>
              {/* Превью видео: как на статье (нативный плеер) */}
              {block.previewUrl !== null && (
                <video
                  src={block.previewUrl}
                  controls
                  preload="metadata"
                  className={styles.blockPreviewVideo}
                >
                  <track kind="captions" />
                </video>
              )}
            </>
          )}
          {block.source === "link" && (
            <div>
              <Input
                aria-label="Ссылка на видео"
                inputClassName={styles.blockLinkInput}
                placeholder="https://ссылка на видео"
                value={block.url}
                onChange={(event: ChangeEvent<HTMLInputElement>) => {
                  onPatch({ url: event.target.value });
                }}
              />
              {block.url.trim() !== "" && !isHttpsUrl(block.url.trim()) && (
                <p className={styles.blockErrorText}>
                  Ссылка должна начинаться с https://
                </p>
              )}
            </div>
          )}
        </>
      )}
      {block.kind === "video_link" && (
        <div>
          <Input
            aria-label="Ссылка на видео"
            inputClassName={styles.blockLinkInput}
            placeholder="https://ссылка на видео"
            value={block.url}
            onChange={(event: ChangeEvent<HTMLInputElement>) => {
              onPatch({ url: event.target.value });
            }}
          />
          {block.url.trim() !== "" && !isHttpsUrl(block.url.trim()) && (
            <p className={styles.blockErrorText}>
              Ссылка должна начинаться с https://
            </p>
          )}
        </div>
      )}
      {block.kind === "gallery" && (
        <>
          <label className={styles.blockFileButton}>
            {block.entries.length > 0 ? "Добавить фото" : "Выбрать фото"}
            <input
              type="file"
              multiple
              accept={IMAGE_ACCEPT.join(",")}
              className={styles.blockFileInput}
              onChange={(event) => {
                onGalleryFilesChange(event);
              }}
            />
          </label>
          {block.entries.length > 0 && (
            <div className={styles.galleryEditorGrid}>
              {block.entries.map((entry) => (
                <div className={styles.galleryEditorThumb} key={entry.localId}>
                  {entry.previewUrl !== null && (
                    <img
                      src={entry.previewUrl}
                      alt={entry.title}
                      className={styles.galleryEditorImage}
                    />
                  )}
                  {entry.status === "uploading" && (
                    <span className={styles.galleryEditorBadge}>
                      {String(entry.progress)}%
                    </span>
                  )}
                  {entry.status === "error" && (
                    <span
                      className={cn(
                        styles.galleryEditorBadge,
                        styles.galleryEditorBadgeError,
                      )}
                      title={entry.errorMessage}
                    >
                      ошибка
                    </span>
                  )}
                  <span
                    className={styles.galleryEditorRemove}
                    title="Удалить фото"
                    onClick={() => {
                      onRemoveGalleryEntry(entry.localId);
                    }}
                  >
                    <Icons.IngredientDelete />
                  </span>
                </div>
              ))}
            </div>
          )}
          {galleryErrorLines(block.entries).length > 0 && (
            <div className={styles.galleryEditorErrors}>
              {galleryErrorLines(block.entries).map((errorLine) => (
                <span key={errorLine.entryKey}>{errorLine.text}</span>
              ))}
            </div>
          )}
          {/* Вариант показа галереи: видимый segmented-control
              под миниатюрами (контрол рядом с тем, что меняет) */}
          {block.entries.length > 0 && (
            <div
              className={styles.blockLayoutToggle}
              role="group"
              aria-label="Разметка галереи"
            >
              {GALLERY_LAYOUT_OPTIONS.map((layout) => (
                <button
                  key={layout}
                  type="button"
                  title={GALLERY_LAYOUT_TITLES[layout]}
                  aria-pressed={block.layout === layout}
                  className={cn(styles.blockLayoutOption, {
                    [styles.blockLayoutOptionActive]: block.layout === layout,
                  })}
                  onClick={() => {
                    onPatch({ layout });
                  }}
                >
                  {GALLERY_LAYOUT_LABELS[layout]}
                </button>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
