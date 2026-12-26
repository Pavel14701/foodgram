export type Styles = {
  attachments: string;
  embed: string;
  gallery: string;
  gallery__item: string;
  linkCard: string;
  linkCard__cta: string;
  linkCard__host: string;
  linkCard__icon: string;
  linkCard__text: string;
  video: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
