import cn from "classnames";
import { NavLink } from "react-router";
import type { NavLinkProps } from "react-router";
import type { ReactElement, ReactNode } from "react";
import styles from "../layout.module.scss";

export interface LinkComponentProps extends Omit<
  NavLinkProps,
  | "to"
  | "className"
  | "children"
  | "title"
  | "style"
  | "onMouseEnter"
  | "onMouseLeave"
> {
  href: string;
  title: ReactNode;
  className?: string | undefined;
  exact?: boolean | undefined;
  activeClassName?: string | undefined;
  style?: NavLinkProps["style"];
  onMouseEnter?: NavLinkProps["onMouseEnter"];
  onMouseLeave?: NavLinkProps["onMouseLeave"];
}

export function LinkComponent(props: LinkComponentProps): ReactElement {
  const {
    href,
    title,
    className,
    style,
    onMouseEnter,
    onMouseLeave,
    ...rest
  } = props;
  delete rest.exact;
  delete rest.activeClassName;
  return (
    <NavLink
      className={cn(styles.link, className)}
      to={href}
      {...(style !== undefined && { style })}
      {...(onMouseEnter !== undefined && { onMouseEnter })}
      {...(onMouseLeave !== undefined && { onMouseLeave })}
      {...rest}
    >
      {title}
    </NavLink>
  );
}

export default LinkComponent;
