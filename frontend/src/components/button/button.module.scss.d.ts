export type Styles = {
  button: string;
  button_disabled: string;
  button_style_dark: string;
  button_style_light: string;
  button_style_none: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
