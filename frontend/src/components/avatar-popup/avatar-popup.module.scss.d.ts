export type Styles = {
  button_overlay: string;
  error: string;
  fileInput: string;
  image: string;
  imageOverlay: string;
  info: string;
  popup: string;
  popup__close: string;
  popup__content: string;
  popup__title: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
