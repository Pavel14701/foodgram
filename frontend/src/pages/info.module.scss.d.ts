export type Styles = {
  card: string;
  cardText: string;
  cardTitle: string;
  chip: string;
  chips: string;
  grid: string;
  grid2: string;
  hero: string;
  heroText: string;
  heroTitle: string;
  info: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
