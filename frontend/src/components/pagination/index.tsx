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
      {Array.from({ length: pagesCount }, (_unused, index) => index + 1).map(
        (pageNumber) => {
          return (
            <div
              className={cn(styles.paginationItem, {
                [styles.paginationItemActive]: pageNumber === active,
              })}
              onClick={() => {
                onButtonClick(pageNumber);
              }}
              key={pageNumber}
            >
              {pageNumber}
            </div>
          );
        },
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
