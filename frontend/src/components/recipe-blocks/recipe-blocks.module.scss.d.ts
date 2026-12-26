export type Styles = {
  blocks: string;
  embed: string;
  gallery: string;
  galleryImage: string;
  image: string;
  linkCard: string;
  linkCardCta: string;
  linkCardHost: string;
  linkCardIcon: string;
  linkCardText: string;
  text: string;
  video: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
