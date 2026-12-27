export type Styles = {
  card: string;
  cardText: string;
  cardTitle: string;
  docNote: string;
  grid: string;
  hero: string;
  heroActions: string;
  heroButton: string;
  heroText: string;
  heroTitle: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
