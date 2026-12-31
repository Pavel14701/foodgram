import cn from "classnames";
import type { ReactElement } from "react";
import { Icons } from "../icons";
import styles from "../card.module.scss";

export interface PaginationProps {
  count?: number | undefined;
  limit?: number | undefined;
  page?: number | undefined;
  onPageChange: (page: number) => void;
}

// Окно страниц: максимум 5 номеров при любом числе страниц, как в
// стандартном меню управления страницей (первая, предыдущая, текущая,
// следующая, последняя). Стрелки остаются снаружи окна. total <= 5 -
// все номера; иначе края (1 и total) плюс соседи текущей, недостающие
// добираются ближайшими номерами со стороны, где больше места.
// Иначе при сотнях страниц в DOM попадали бы все номера.
function pageWindow(active: number, total: number): (number | "dots")[] {
  if (total <= 0) {
    return [];
  }
  if (total <= 5) {
    return Array.from({ length: total }, (_unused, index) => index + 1);
  }
  const picked = new Set<number>();
  for (const pageNum of [1, total, active - 1, active, active + 1]) {
    if (pageNum >= 1 && pageNum <= total) {
      picked.add(pageNum);
    }
  }
  const preferRight = active * 2 <= total;
  let offset = 2;
  while (picked.size < 5) {
    const first = preferRight ? active + offset : active - offset;
    const second = preferRight ? active - offset : active + offset;
    for (const candidate of [first, second]) {
      if (picked.size >= 5) {
        break;
      }
      if (candidate >= 1 && candidate <= total && !picked.has(candidate)) {
        picked.add(candidate);
      }
    }
    offset += 1;
  }
  const sorted = [...picked].sort((left, right) => left - right);
  const out: (number | "dots")[] = [];
  let prev = 0;
  for (const pageNum of sorted) {
    if (pageNum - prev > 1) {
      out.push("dots");
    }
    out.push(pageNum);
    prev = pageNum;
  }
  return out;
}

export function Pagination({
  count = 0,
  limit = 6,
  page = 1,
  onPageChange,
}: PaginationProps): ReactElement | null {
  const pagesCount = Math.ceil(count / limit);
  if (count === 0 || pagesCount <= 1) {
    return null;
  }
  const active = page;
  const items = pageWindow(active, pagesCount);
  return (
    <div className={styles.pagination}>
      {/* Настоящие кнопки: с клавиатуры страницы переключаются,
          крайние стрелки.disabled: клик и фокус исключены. */}
      <button
        type="button"
        className={cn(styles.arrow, styles.arrowLeft, {
          [styles.arrowDisabled]: active === 1,
        })}
        disabled={active === 1}
        aria-label="Предыдущая страница"
        onClick={() => {
          onPageChange(active - 1);
        }}
      >
        <Icons.PaginationArrow />
      </button>
      {items.map((entry, index) =>
        entry === "dots" ? (
          <div
            className={cn(styles.paginationItem, styles.paginationDots)}
            key={`dots-${String(index)}`}
            aria-hidden="true"
          >
            ...
          </div>
        ) : (
          <button
            type="button"
            className={cn(styles.paginationItem, {
              [styles.paginationItemActive]: entry === active,
            })}
            aria-label={`Страница ${String(entry)}`}
            aria-current={entry === active ? "page" : undefined}
            onClick={() => {
              onPageChange(entry);
            }}
            key={entry}
          >
            {entry}
          </button>
        ),
      )}
      <button
        type="button"
        className={cn(styles.arrow, styles.arrowRight, {
          [styles.arrowDisabled]: active === pagesCount,
        })}
        disabled={active === pagesCount}
        aria-label="Следующая страница"
        onClick={() => {
          onPageChange(active + 1);
        }}
      >
        <Icons.PaginationArrow />
      </button>
    </div>
  );
}

export default Pagination;
