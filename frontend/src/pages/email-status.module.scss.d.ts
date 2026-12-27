export type Styles = {
  actions: string;
  button: string;
  center: string;
  form: string;
  message: string;
  note: string;
  title: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
