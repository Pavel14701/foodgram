export type Styles = {
  button: string;
  center: string;
  fileInput: string;
  forgotLink: string;
  form: string;
  link: string;
  successNote: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
