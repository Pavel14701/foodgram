import { useContext } from "react";
import type { ReactElement } from "react";
import { useLocation } from "react-router";
import { AccountMobile } from "../account-mobile";
import { Button } from "../button";
import { LinkComponent } from "../link";
import { AuthContext } from "../../contexts";
import { NotLoggedInMenu } from "../../configs/navigation";
import styles from "../account-menu/account-menu.module.scss";

export interface AccountMenuMobileProps {
  onSignOut: () => void;
  orders: number;
}

export function AccountMenuMobile({
  onSignOut,
}: AccountMenuMobileProps): ReactElement {
  const authContext = useContext(AuthContext);
  const location = useLocation();
  if (!authContext) {
    return (
      <div className={styles.menu}>
        {NotLoggedInMenu.map((navItem) => {
          return location.pathname === navItem.href ? (
            <Button
              key={navItem.href}
              href={navItem.href}
              modifier="style_dark"
              className={styles.menuButton}
            >
              {navItem.title}
            </Button>
          ) : (
            <LinkComponent
              key={navItem.href}
              title={navItem.title}
              href={navItem.href}
              exact
              className={styles.menuLink}
            />
          );
        })}
      </div>
    );
  }
  return (
    <div className={styles.menu}>
      <AccountMobile onSignOut={onSignOut} />
    </div>
  );
}

export default AccountMenuMobile;
