import cn from "classnames";
import type { ReactElement } from "react";
import { defaultTagRank } from "../../configs/tags";
import { Tag } from "../tag";
import styles from "../card.module.scss";

export interface TagsContainerTag {
  id: number;
  name: string;
  slug?: string | undefined;
}

export interface TagsContainerProps {
  tags?: readonly TagsContainerTag[] | undefined;
  className?: string | undefined;
  /** Показать первые limit тегов + счётчик "+N" (на карточке: 3). */
  limit?: number | undefined;
}

interface OrderedTag {
  id: number;
  name: string;
  slug?: string | undefined;
}

/**
 * Порядок показа: дефолтные теги ТЗ первыми (в порядке сида
 * DEFAULT_TAG_SLUGS), затем остальные в порядке API. Сортировка
 * стабильная: равные ранги сохраняют порядок API.
 */
function orderTags(tags: readonly TagsContainerTag[]): OrderedTag[] {
  return tags
    .map((tag, index) => ({ tag, index }))
    .sort((left, right) => {
      const rankDiff =
        defaultTagRank(left.tag.slug) - defaultTagRank(right.tag.slug);
      return rankDiff !== 0 ? rankDiff : left.index - right.index;
    })
    .map((entry) => entry.tag);
}

/** Подпись счётчика скрытых тегов: "Ещё теги: A, B, C". */
function moreLabel(hidden: readonly OrderedTag[]): string {
  return `Ещё теги: ${hidden.map((tag) => tag.name).join(", ")}`;
}

export function TagsContainer({
  tags,
  className,
  limit,
}: TagsContainerProps): ReactElement | null {
  if (!tags) {
    return null;
  }
  // Без лимита порядок API не трогаем (страница рецепта/превью: "как
  // сейчас"); при лимите порядок выбора: дефолтные ТЗ первыми.
  const exceeds = limit !== undefined && tags.length > limit;
  const ordered = exceeds ? orderTags(tags) : [...tags];
  const visible = exceeds ? ordered.slice(0, limit) : ordered;
  const hidden = exceeds ? ordered.slice(limit) : [];
  return (
    <div className={cn(styles["tags-container"], className)}>
      {visible.map((tag) => {
        return <Tag key={tag.id} name={tag.name} />;
      })}
      {hidden.length > 0 && (
        <div
          className={styles.tagMore}
          title={moreLabel(hidden)}
          aria-label={moreLabel(hidden)}
        >
          +{String(hidden.length)}
        </div>
      )}
    </div>
  );
}

export default TagsContainer;
