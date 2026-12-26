import cn from "classnames";
import type { ReactElement } from "react";
import { Tag } from "../tag";
import styles from "../card.module.scss";

export interface TagsContainerProps {
  tags?: readonly { id: number; name: string }[] | undefined;
  className?: string | undefined;
}

export function TagsContainer({
  tags,
  className,
}: TagsContainerProps): ReactElement | null {
  if (!tags) {
    return null;
  }
  return (
    <div className={cn(styles["tags-container"], className)}>
      {tags.map((tag) => {
        return <Tag key={tag.id} name={tag.name} />;
      })}
    </div>
  );
}

export default TagsContainer;
