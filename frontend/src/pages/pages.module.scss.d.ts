export type Styles = {
  button: string;
  buttonSubscribe: string;
  buttonSubscribeActive: string;
  cart: string;
  center: string;
  container: string;
  empty: string;
  form: string;
  jpg: string;
  root: string;
  tagRow: string;
  tagRowRemove: string;
  tagSearchBox: string;
  tagSearchEmpty: string;
  tagSearchField: string;
  tagSearchIcon: string;
  tagSearchOption: string;
  tagSearchOptionActive: string;
  tagSearchOptions: string;
  tagSearchWrap: string;
  text: string;
  texts: string;
  title: string;
  titleText: string;
  titleTextBox: string;
  user: string;
  userAvatar: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
