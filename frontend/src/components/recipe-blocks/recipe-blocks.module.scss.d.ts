export type Styles = {
  blocks: string;
  embed: string;
  gallery: string;
  galleryCarousel: string;
  galleryCarouselArrow: string;
  galleryCarouselArrowNext: string;
  galleryCarouselArrowPrev: string;
  galleryCarouselDot: string;
  galleryCarouselDotActive: string;
  galleryCarouselDots: string;
  galleryCarouselFrame: string;
  galleryCarouselImage: string;
  galleryCarouselSlide: string;
  galleryCarouselTrack: string;
  galleryCollage: string;
  galleryCollageFeatured: string;
  galleryCollageImage: string;
  galleryCollageTwo: string;
  galleryImage: string;
  galleryStrip: string;
  galleryStripImage: string;
  image: string;
  imageFloatLeft: string;
  imageFloatRight: string;
  imageNormal: string;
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
