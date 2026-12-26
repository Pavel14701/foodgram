export type Styles = {
  closeBtn: string;
  container: string;
  popup: string;
  popup__button: string;
  popup__buttons: string;
  popup__close: string;
  popup__content: string;
  popup__title: string;
  text: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
