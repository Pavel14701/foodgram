import type { ReactElement } from "react";
import { RecipesList } from "../../components";

export interface MainProps {
  updateOrders: (add: boolean) => void;
}

export function Main({ updateOrders }: MainProps): ReactElement {
  return <RecipesList title="Рецепты" updateOrders={updateOrders} />;
}

export default Main;
