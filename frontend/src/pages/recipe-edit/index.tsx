import type { ReactElement } from "react";
import { useParams } from "react-router";
import { RecipeForm } from "../../components";

export interface RecipeEditProps {
  onItemDelete?: (() => void) | undefined;
}

export function RecipeEdit({ onItemDelete }: RecipeEditProps): ReactElement {
  const { id } = useParams();
  const recipeId = Number(id ?? "");

  return (
    <RecipeForm mode="edit" recipeId={recipeId} onItemDelete={onItemDelete} />
  );
}

export default RecipeEdit;
