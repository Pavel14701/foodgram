export type Styles = {
  App: string;
  "App-header": string;
  "App-link": string;
  "App-logo": string;
  "App-logo-spin": string;
  loading: string;
  root: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
