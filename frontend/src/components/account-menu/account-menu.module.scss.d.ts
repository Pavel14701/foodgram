export type Styles = {
  menu: string;
  menuButton: string;
  menuLink: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
