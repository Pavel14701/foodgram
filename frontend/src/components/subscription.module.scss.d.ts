export type Styles = {
  button: string;
  container: string;
  fileInput: string;
  image: string;
  imageOverlay: string;
  jpg: string;
  label: string;
  subscription: string;
  subscriptionAvatar: string;
  subscriptionBody: string;
  subscriptionButton: string;
  subscriptionFooter: string;
  subscriptionHeader: string;
  subscriptionItem: string;
  subscriptionItems: string;
  subscriptionLink: string;
  subscriptionList: string;
  subscriptionMore: string;
  subscriptionRecipe: string;
  subscriptionRecipeImage: string;
  subscriptionRecipeLink: string;
  subscriptionRecipeText: string;
  subscriptionRecipeTitle: string;
  subscriptionTitle: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
