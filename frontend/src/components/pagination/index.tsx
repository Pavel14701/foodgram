import cn from "classnames";
import type { ReactElement } from "react";
import { Icons } from "../icons";
import styles from "../card.module.scss";

export interface PaginationProps {
  count?: number | undefined;
  limit?: number | undefined;
  initialActive?: number | undefined;
  page?: number | undefined;
  onPageChange: (page: number) => void;
}

// Окно страниц: первая и последняя всегда, 2-3 соседних с текущей,
// между окном и краями — многоточие. Иначе при сотнях страниц
// в DOM попадали бы все номера.
function pageWindow(active: number, total: number): (number | "dots")[] {
  if (total <= 7) {
    return Array.from({ length: total }, (_unused, index) => index + 1);
  }
  const near = new Set<number>(
    [1, total, active - 1, active, active + 1].flatMap((pageNum) =>
      pageNum >= 1 && pageNum <= total ? [pageNum] : [],
    ),
  );
  if (active <= 4) {
    near.add(2);
    near.add(3);
    near.add(4);
  }
  if (active >= total - 3) {
    near.add(total - 1);
    near.add(total - 2);
    near.add(total - 3);
  }
  const sorted = [...near].sort((left, right) => left - right);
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
  const onButtonClick = (nextPage: number): void => {
    onPageChange(nextPage);
  };
  const pagesCount = Math.ceil(count / limit);
  if (count === 0 || pagesCount <= 1) {
    return null;
  }
  const active = page;
  const items = pageWindow(active, pagesCount);
  return (
    <div className={styles.pagination}>
      <div
        className={cn(styles.arrow, styles.arrowLeft, {
          [styles.arrowDisabled]: active === 1,
        })}
        onClick={() => {
          if (active === 1) {
            return;
          }
          onButtonClick(active - 1);
        }}
      >
        <Icons.PaginationArrow />
      </div>
      {items.map((entry, index) =>
        entry === "dots" ? (
          <div
            className={cn(styles.paginationItem, styles.paginationDots)}
            key={`dots-${String(index)}`}
          >
            …
          </div>
        ) : (
          <div
            className={cn(styles.paginationItem, {
              [styles.paginationItemActive]: entry === active,
            })}
            onClick={() => {
              onButtonClick(entry);
            }}
            key={entry}
          >
            {entry}
          </div>
        ),
      )}
      <div
        className={cn(styles.arrow, styles.arrowRight, {
          [styles.arrowDisabled]: active === pagesCount,
        })}
        onClick={() => {
          if (active === pagesCount) {
            return;
          }
          onButtonClick(active + 1);
        }}
      >
        <Icons.PaginationArrow />
      </div>
    </div>
  );
}

export default Pagination;
