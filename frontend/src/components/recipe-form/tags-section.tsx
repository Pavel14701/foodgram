import cn from "classnames";
import type {
  ChangeEvent,
  KeyboardEvent,
  ReactElement,
  RefObject,
} from "react";
import { Icons } from "../icons";
import { Input } from "../input";
import styles from "../../pages/recipe.module.scss";
import { MAX_RECIPE_TAGS } from "./shared";
import type { TagsView } from "./use-tags";

interface TagsSectionProps {
  /** Якорь раздела: скролл при валидации и подсветка. */
  anchorRef: RefObject<HTMLDivElement | null>;
  highlight: boolean;
  /** Текст подсказки валидации; null - подсказки нет. */
  hint: string | null;
  /** Производные величины раздела тегов. */
  view: TagsView;
  tagSearch: string;
  tagError: string;
  duplicateTagId: number | null;
  onSearchChange: (nextValue: string) => void;
  onSearchFocus: () => void;
  /** Enter в поле поиска: добавить тег из поиска. */
  onSearchEnter: () => void;
  /** Клик по "Добавить" (вне лимита). */
  onAddClick: () => void;
  /** Выбор существующего тега из дропдауна. */
  onSelectTag: (tagId: number | string) => void;
  /** Клик по варианту "Добавить..." для нового тега. */
  onAddNewTag: () => void;
  /** Снятие выбранного тега крестиком на чипе. */
  onRemoveTag: (tagId: number) => void;
}

/** Раздел "Теги": поиск с дропдауном, счётчик лимита, чипсы выбранных. */
export function TagsSection({
  anchorRef,
  highlight,
  hint,
  view,
  tagSearch,
  tagError,
  duplicateTagId,
  onSearchChange,
  onSearchFocus,
  onSearchEnter,
  onAddClick,
  onSelectTag,
  onAddNewTag,
  onRemoveTag,
}: TagsSectionProps): ReactElement {
  const {
    selectedTagsCount,
    tagsAtLimit,
    selectedTagChips,
    matchingTags,
    canOfferNewTag,
    showTagDropdown,
  } = view;
  return (
    <div
      ref={anchorRef}
      className={cn(styles.tagsBlock, styles.section, {
        [styles.validationHighlight]: highlight,
      })}
    >
      <div className={styles.tagsHeader}>
        <label className={styles.blocksLabel}>Теги</label>
        <span className={styles.tagsCounter}>
          {String(selectedTagsCount)}/{String(MAX_RECIPE_TAGS)}
        </span>
      </div>
      <div className={styles.tagSearchRow}>
        <Input
          aria-label="Поиск тега"
          inputClassName={styles.tagSearchInput}
          placeholder="Название тега"
          value={tagSearch}
          disabled={tagsAtLimit}
          onChange={(event: ChangeEvent<HTMLInputElement>) => {
            onSearchChange(event.target.value);
          }}
          onFocus={() => {
            onSearchFocus();
          }}
          onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
            if (event.key === "Enter") {
              event.preventDefault();
              onSearchEnter();
            }
          }}
        />
        <div
          className={cn(styles.tagAddButton, {
            [styles.tagAddButtonDisabled]: tagsAtLimit,
          })}
          onClick={() => {
            if (!tagsAtLimit) {
              onAddClick();
            }
          }}
        >
          Добавить
        </div>
        {showTagDropdown && (
          <div className={styles.tagOptions}>
            {matchingTags.map((tag) => (
              <div
                key={tag.id}
                className={styles.tagOption}
                onClick={() => {
                  onSelectTag(tag.id);
                }}
              >
                {tag.name}
              </div>
            ))}
            {canOfferNewTag && (
              <div
                className={styles.tagOption}
                onClick={() => {
                  onAddNewTag();
                }}
              >
                Добавить «{tagSearch.trim()}»
              </div>
            )}
          </div>
        )}
      </div>
      {tagsAtLimit && (
        <p className={styles.tagsLimitNote}>
          Максимум {String(MAX_RECIPE_TAGS)} тегов
        </p>
      )}
      {tagError && <p className={styles.error}>{tagError}</p>}
      {selectedTagChips.length > 0 && (
        <div className={styles.tagChips}>
          {selectedTagChips.map((tag) => (
            <div
              key={tag.id}
              className={cn(styles.tagChip, {
                [styles.tagChipDuplicate]: duplicateTagId === tag.id,
              })}
            >
              <span className={styles.tagChipName}>{tag.name}</span>
              <span
                className={styles.tagChipRemove}
                title="Убрать тег"
                onClick={() => {
                  onRemoveTag(tag.id);
                }}
              >
                <Icons.IngredientDelete />
              </span>
            </div>
          ))}
        </div>
      )}
      {hint !== null && (
        <p role="alert" className={styles.validationMessage}>
          {hint}
        </p>
      )}
    </div>
  );
}
