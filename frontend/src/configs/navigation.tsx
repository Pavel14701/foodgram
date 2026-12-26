import type { ReactElement } from "react";
import { Icons } from "../components/icons";

export interface NavItem {
  title: string;
  href: string;
  auth: boolean;
}

export interface UserMenuItem extends NavItem {
  icon: ReactElement;
}

const navigation: NavItem[] = [
  {
    title: "Рецепты",
    href: "/recipes",
    auth: false,
  },
  {
    title: "Создать рецепт",
    href: "/recipes/create",
    auth: true,
  },
];

export const UserMenu: UserMenuItem[] = [
  {
    title: "Мои подписки",
    href: "/subscriptions",
    auth: true,
    icon: <Icons.SubscriptionsMenu />,
  },
  {
    title: "Избранное",
    href: "/favorites",
    auth: true,
    icon: <Icons.SavedMenu />,
  },
  {
    title: "Сменить пароль",
    href: "/change-password",
    auth: true,
    icon: <Icons.ResetPasswordMenu />,
  },
];

export const NotLoggedInMenu: NavItem[] = [
  {
    title: "Войти",
    href: "/signin",
    auth: false,
  },
  {
    title: "Создать аккаунт",
    href: "/signup",
    auth: false,
  },
];

export default navigation;
