export type Styles = {
  block: string;
  hint: string;
  mailouts: string;
  note: string;
  pillDisabled: string;
  resendButton: string;
  status: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
