export type Styles = {
  editor: string;
  editorArea: string;
  editorBox: string;
  "is-editor-empty": string;
  linkApply: string;
  linkCancel: string;
  linkError: string;
  linkInput: string;
  linkRemove: string;
  linkRow: string;
  tool: string;
  toolActive: string;
  toolBold: string;
  toolItalic: string;
  toolStrike: string;
  toolText: string;
  toolbar: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
