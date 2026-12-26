export type Styles = {
  button: string;
  center: string;
  fileInput: string;
  form: string;
  link: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
