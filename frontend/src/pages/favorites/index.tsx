import type { ReactElement } from "react";
import { RecipesList } from "../../components";

export interface FavoritesProps {
  updateOrders: (add: boolean) => void;
  loggedIn?: boolean | null | undefined;
}

export function Favorites({ updateOrders }: FavoritesProps): ReactElement {
  return (
    <RecipesList
      title="Избранное"
      is_favorited={1}
      updateOrders={updateOrders}
    />
  );
}

export default Favorites;
