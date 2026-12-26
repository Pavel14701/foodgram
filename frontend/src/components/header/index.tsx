import type { ReactElement } from "react";
import { Container } from "../container";
import { LinkComponent } from "../link";
import { Nav } from "../nav";
import LogoHeader from "../../images/logo-header.png";
import styles from "../layout.module.scss";

export interface HeaderProps {
  loggedIn: boolean | null;
  onSignOut: () => void;
  orders: number;
}

export function Header({
  loggedIn,
  onSignOut,
  orders,
}: HeaderProps): ReactElement {
  return (
    <header className={styles.header}>
      <Container>
        <div className={styles.headerContent}>
          <LinkComponent
            className={styles.headerLink}
            title={
              <img
                className={styles.headerLogo}
                src={LogoHeader}
                alt="Foodgram"
              />
            }
            href="/"
          />
          <Nav loggedIn={loggedIn} onSignOut={onSignOut} orders={orders} />
        </div>
      </Container>
    </header>
  );
}

export default Header;
