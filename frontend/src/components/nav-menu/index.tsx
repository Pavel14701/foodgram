import cn from "classnames";
import type { ReactElement } from "react";
import { useLocation } from "react-router";
import navigation from "../../configs/navigation";
import type { NavItem } from "../../configs/navigation";
import { Button } from "../button";
import { LinkComponent } from "../link";
import styles from "../layout.module.scss";

export interface NavMenuProps {
  loggedIn: boolean | null;
}

function renderMenuItem(
  loggedIn: boolean | null,
  navItem: NavItem,
  pathname: string,
): ReactElement | null {
  if (!loggedIn && navItem.auth) {
    return null;
  }
  return (
    <li
      className={cn(styles["nav-menu__item"], {
        [styles["nav-menu__item_active"]]: false,
      })}
      key={navItem.href}
    >
      {pathname === navItem.href ? (
        <Button
          href={navItem.href}
          modifier="style_dark"
          className={styles["nav-menu__button"]}
        >
          {navItem.title}
        </Button>
      ) : (
        <LinkComponent
          title={navItem.title}
          href={navItem.href}
          exact
          className={styles["nav-menu__link"]}
        />
      )}
    </li>
  );
}

export function NavMenu({ loggedIn }: NavMenuProps): ReactElement {
  const location = useLocation();
  return (
    <ul className={styles["nav-menu"]}>
      {navigation.map((navItem) =>
        renderMenuItem(loggedIn, navItem, location.pathname),
      )}
    </ul>
  );
}

export default NavMenu;
