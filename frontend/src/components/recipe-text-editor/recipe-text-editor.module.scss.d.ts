export type Styles = {
  bubble: string;
  bubbleLinkApply: string;
  bubbleLinkCancel: string;
  bubbleLinkError: string;
  bubbleLinkInput: string;
  bubbleLinkRemove: string;
  bubbleLinkRow: string;
  bubbleTool: string;
  bubbleToolActive: string;
  bubbleToolText: string;
  editor: string;
  editorArea: string;
  editorBox: string;
  "is-editor-empty": string;
  toolBold: string;
  toolItalic: string;
  toolStrike: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
