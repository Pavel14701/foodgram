import cn from "classnames";
import type { ChangeEvent, ReactElement, RefObject } from "react";
import type { RecipeBlockDraft } from "../../utils/recipe-blocks";
import { Icons } from "../icons";
import styles from "../../pages/recipe.module.scss";
import { BlockBody } from "./block-body";
import { blockAnchorKey } from "./validation";
import type { ValidationHint } from "./validation";

type BlockKind = "text" | "image" | "video" | "gallery";

interface BlocksEditorProps {
  /** Якорь раздела: скролл при валидации и подсветка. */
  anchorRef: RefObject<HTMLDivElement | null>;
  /** Подсветка обёртки раздела (якорь "blocks"). */
  highlight: boolean;
  /** Текущий якорь подсветки карточек блоков ("block:{localId}" или null). */
  highlightAnchor: string | null;
  /** Подсказка валидации целиком: якорь у каждого блока свой. */
  validationHint: ValidationHint | null;
  blocks: RecipeBlockDraft[];
  blocksError: string;
  /** Рефы карточек блоков: якоря для скролла. */
  blockAnchorsRef: RefObject<Map<string, HTMLDivElement>>;
  onAddBlock: (kind: BlockKind) => void;
  onMoveBlock: (blockLocalId: string, direction: "up" | "down") => void;
  onRemoveBlock: (blockLocalId: string) => void;
  onPatchBlock: (
    blockLocalId: string,
    patch: Partial<RecipeBlockDraft>,
  ) => void;
  onBlockFileChange: (
    blockLocalId: string,
    isVideo: boolean,
    event: ChangeEvent<HTMLInputElement>,
  ) => void;
  onGalleryFilesChange: (
    blockLocalId: string,
    event: ChangeEvent<HTMLInputElement>,
  ) => void;
  onRemoveGalleryEntry: (blockLocalId: string, entryLocalId: string) => void;
}

/**
 * Раздел "Контент рецепта": карточки блоков с панелью контролов
 * (вверх, вниз, удалить), зона добавления и ошибки выбора файлов.
 */
export function BlocksEditor({
  anchorRef,
  highlight,
  highlightAnchor,
  validationHint,
  blocks,
  blocksError,
  blockAnchorsRef,
  onAddBlock,
  onMoveBlock,
  onRemoveBlock,
  onPatchBlock,
  onBlockFileChange,
  onGalleryFilesChange,
  onRemoveGalleryEntry,
}: BlocksEditorProps): ReactElement {
  const firstTextIndex = blocks.findIndex((entry) => entry.kind === "text");
  return (
    <div
      ref={anchorRef}
      className={cn(styles.blocksEditor, styles.section, {
        [styles.validationHighlight]: highlight,
      })}
    >
      <label className={styles.blocksLabel}>Контент рецепта</label>
      <p className={styles.blocksHint}>
        Блоки: текст, фото, видео, галерея. Порядок - стрелками в меню блока.
      </p>
      <div className={styles.blocksList}>
        {blocks.map((block, index) => (
          <div
            className={cn(styles.blockCard, {
              [styles.blockCardHighlight]:
                highlightAnchor === blockAnchorKey(block.localId),
            })}
            key={block.localId}
            ref={(element) => {
              if (element === null) {
                blockAnchorsRef.current.delete(block.localId);
                return;
              }
              blockAnchorsRef.current.set(block.localId, element);
            }}
          >
            {/* Контролы блока (↑ ↓ ✕): панель в потоке над телом блока, видны всегда */}
            <div className={styles.blockControls}>
              <button
                type="button"
                title="Переместить вверх"
                aria-label="Переместить вверх"
                className={cn(styles.blockControl, {
                  [styles.blockControlDisabled]: index === 0,
                })}
                disabled={index === 0}
                onClick={() => {
                  onMoveBlock(block.localId, "up");
                }}
              >
                <Icons.ArrowUp />
              </button>
              <button
                type="button"
                title="Переместить вниз"
                aria-label="Переместить вниз"
                className={cn(styles.blockControl, {
                  [styles.blockControlDisabled]: index === blocks.length - 1,
                })}
                disabled={index === blocks.length - 1}
                onClick={() => {
                  onMoveBlock(block.localId, "down");
                }}
              >
                <Icons.ArrowDown />
              </button>
              <button
                type="button"
                title="Удалить блок"
                aria-label="Удалить блок"
                className={cn(styles.blockControl, styles.blockControlRemove)}
                onClick={() => {
                  onRemoveBlock(block.localId);
                }}
              >
                <Icons.IngredientDelete />
              </button>
            </div>
            <BlockBody
              block={block}
              isFirstText={index === firstTextIndex}
              onPatch={(patch) => {
                onPatchBlock(block.localId, patch);
              }}
              onFileChange={(isVideo, event) => {
                onBlockFileChange(block.localId, isVideo, event);
              }}
              onGalleryFilesChange={(event) => {
                onGalleryFilesChange(block.localId, event);
              }}
              onRemoveGalleryEntry={(entryLocalId) => {
                onRemoveGalleryEntry(block.localId, entryLocalId);
              }}
            />
            {validationHint?.anchor === blockAnchorKey(block.localId) && (
              <p role="alert" className={styles.validationMessage}>
                {validationHint.message}
              </p>
            )}
          </div>
        ))}
      </div>
      {blocksError && <p className={styles.error}>{blocksError}</p>}
      {/* Зона добавления: компактный ряд ghost-кнопок под последним блоком */}
      <div className={styles.blocksAddRow}>
        <div
          className={styles.blocksAddButton}
          role="button"
          tabIndex={0}
          onClick={() => {
            onAddBlock("text");
          }}
        >
          + Текст
        </div>
        <div
          className={styles.blocksAddButton}
          role="button"
          tabIndex={0}
          onClick={() => {
            onAddBlock("image");
          }}
        >
          + Фото
        </div>
        <div
          className={styles.blocksAddButton}
          role="button"
          tabIndex={0}
          onClick={() => {
            onAddBlock("video");
          }}
        >
          + Видео
        </div>
        <div
          className={styles.blocksAddButton}
          role="button"
          tabIndex={0}
          onClick={() => {
            onAddBlock("gallery");
          }}
        >
          + Галерея
        </div>
      </div>
      {validationHint?.anchor === "blocks" && (
        <p role="alert" className={styles.validationMessage}>
          {validationHint.message}
        </p>
      )}
    </div>
  );
}
