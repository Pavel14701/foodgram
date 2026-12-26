import type { ReactElement } from "react";
import { RecipeForm } from "../../components";

export function RecipeCreate(): ReactElement {
  return <RecipeForm mode="create" />;
}

export default RecipeCreate;
