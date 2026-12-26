import { useEffect, useState } from "react";
import type { ReactElement } from "react";
import cn from "classnames";
import { useLocation } from "react-router";
import { AccountMenu } from "../account-menu";
import { AccountMenuMobile } from "../account-menu-mobile";
import { LinkComponent } from "../link";
import { NavMenu } from "../nav-menu";
import { Orders } from "../orders";
import hamburgerImg from "../../images/hamburger-menu.png";
import hamburgerImgClose from "../../images/hamburger-menu-close.png";
import styles from "../layout.module.scss";

export interface NavProps {
  loggedIn: boolean | null;
  onSignOut: () => void;
  orders: number;
}

export function Nav({ loggedIn, onSignOut, orders }: NavProps): ReactElement {
  const [openPath, setOpenPath] = useState<string | null>(null);
  const location = useLocation();
  const menuToggled = openPath === location.pathname;

  useEffect(() => {
    const handleResize = (): void => {
      setOpenPath(null);
    };
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
    };
  }, []);

  return (
    <div className={styles.nav}>
      <LinkComponent
        href="/cart"
        className={styles.nav__orders}
        title={<Orders orders={orders} />}
      />

      <div
        className={styles.menuButton}
        onClick={() => {
          setOpenPath(menuToggled ? null : location.pathname);
        }}
      >
        <img src={menuToggled ? hamburgerImgClose : hamburgerImg} alt="Меню" />
      </div>
      <div className={styles.nav__container}>
        <NavMenu loggedIn={loggedIn} />
        <AccountMenu onSignOut={onSignOut} orders={orders} />
      </div>

      <div
        className={cn(styles["nav__container-mobile"], {
          [styles["nav__container-mobile_visible"]]: menuToggled,
        })}
      >
        <NavMenu loggedIn={loggedIn} />
        <AccountMenuMobile onSignOut={onSignOut} orders={orders} />
      </div>
    </div>
  );
}

export default Nav;
