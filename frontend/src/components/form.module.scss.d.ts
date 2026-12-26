export type Styles = {
  auth: string;
  "checkbox-container": string;
  checkboxGroup: string;
  checkboxGroupItems: string;
  checkbox_active: string;
  container: string;
  error: string;
  errorBox: string;
  form: string;
  formTitle: string;
  input: string;
  inputError: string;
  inputField: string;
  inputLabel: string;
  inputLabelText: string;
  label: string;
  noValues: string;
  textarea: string;
  textareaField: string;
  textareaLabel: string;
  textareaLabelText: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
