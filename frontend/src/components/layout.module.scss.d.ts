export type Styles = {
  asFlex: string;
  container: string;
  footer: string;
  footer__brand: string;
  footer__container: string;
  footer__copyright: string;
  footer__item: string;
  footer__items: string;
  footer__link: string;
  footer__logo: string;
  "footer__menu-item": string;
  "footer__menu-link": string;
  "footer__menu-list": string;
  header: string;
  headerContent: string;
  headerLink: string;
  headerLogo: string;
  jpg: string;
  link: string;
  main: string;
  mainBG: string;
  menuButton: string;
  nav: string;
  "nav-menu": string;
  "nav-menu__button": string;
  "nav-menu__item": string;
  "nav-menu__item_active": string;
  "nav-menu__link": string;
  nav__container: string;
  "nav__container-mobile": string;
  "nav__container-mobile_visible": string;
  nav__orders: string;
  title: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
