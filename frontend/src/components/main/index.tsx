import cn from "classnames";
import type { ReactElement, ReactNode } from "react";
import styles from "../layout.module.scss";

export interface MainProps {
  children?: ReactNode;
  withBG?: boolean | undefined;
  asFlex?: boolean | undefined;
  className?: string | undefined;
}

export function Main({
  children,
  withBG,
  asFlex,
  className,
}: MainProps): ReactElement {
  return (
    <main
      className={cn(styles.main, className, {
        [styles.mainBG]: withBG,
        [styles.asFlex]: asFlex,
      })}
    >
      {children}
    </main>
  );
}

export default Main;
