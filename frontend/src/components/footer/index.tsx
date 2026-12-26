import type { ReactElement } from "react";
import { Container } from "../container";
import { LinkComponent } from "../link";
import LogoFooter from "../../images/logo-footer.png";
import styles from "../layout.module.scss";

const currentYear = new Date().getFullYear();

export function Footer(): ReactElement {
  return (
    <footer className={styles.footer}>
      <Container className={styles.footer__container}>
        <LinkComponent
          href="#"
          className={styles.footer__brand}
          title={
            <img
              src={LogoFooter}
              className={styles.footer__logo}
              alt="Foodgram"
            />
          }
        />

        <div>
          <ul className={styles["footer__menu-list"]}>
            <li className={styles["footer__menu-item"]}>
              <LinkComponent
                title="О проекте"
                href="/about"
                exact
                className={styles["footer__menu-link"]}
              />
            </li>
            <li className={styles["footer__menu-item"]}>
              <LinkComponent
                title="Технологии"
                href="/technologies"
                exact
                className={styles["footer__menu-link"]}
              />
            </li>
          </ul>
        </div>

        <div className={styles.footer__copyright}>© {currentYear}</div>
      </Container>
    </footer>
  );
}

export default Footer;
