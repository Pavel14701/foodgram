export type Styles = {
  account: string;
  accountAvatar: string;
  accountControls: string;
  accountEmail: string;
  accountLink: string;
  accountLinkIcon: string;
  accountLinkItem: string;
  accountLinkTitle: string;
  accountLinks: string;
  accountName: string;
  accountProfile: string;
  imageOverlay: string;
  jpg: string;
  orders: string;
  ordersCounter: string;
};

export type ClassNames = keyof Styles;

declare const styles: Styles;

export default styles;
