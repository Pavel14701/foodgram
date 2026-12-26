import type { QueryClient } from "@tanstack/react-query";
import type { components } from "../api/generated/types";

type RecipeOut = components["schemas"]["RecipeOut"];
type PaginatedRecipeOut = components["schemas"]["PaginatedRecipeOut"];
type UserPublicOut = components["schemas"]["UserPublicOut"];

/** Единственный источник ключей кэша — инлайн-литералы запрещены. */
export const queryKeys = {
  tags: () => ["tags"] as const,
  recipes: (params: RecipesQueryParams) => ["recipes", params] as const,
  recipe: (recipeId: number) => ["recipe", recipeId] as const,
  me: () => ["user", "me"] as const,
  user: (userId: number) => ["user", userId] as const,
  subscriptions: (page: number) => ["subscriptions", { page }] as const,
  cart: () => ["cart", { is_in_shopping_cart: 1 }] as const,
} as const;

/** staleTime по типам данных (см. утверждённую схему кэширования). */
export const STALE = {
  tags: Infinity,
  recipes: 30_000,
  recipe: 30_000,
  me: 300_000,
  user: 60_000,
  subscriptions: 60_000,
  cart: 30_000,
} as const;

export interface RecipesQueryParams {
  page: number;
  tags?: string[];
  is_favorited?: 0 | 1;
  is_in_shopping_cart?: 0 | 1;
  author?: number;
}

/** Полная замена рецепта ответом сервера (списки + карточка). */
export function applyRecipeUpdate(
  client: QueryClient,
  updated: RecipeOut,
): void {
  client.setQueryData<RecipeOut>(queryKeys.recipe(updated.id), updated);
  client.setQueriesData<PaginatedRecipeOut>(
    { queryKey: ["recipes"] },
    (old) =>
      old === undefined
        ? undefined
        : {
            ...old,
            page: {
              ...old.page,
              object_list: old.page.object_list.map((recipe) =>
                recipe.id === updated.id ? updated : recipe,
              ),
            },
          },
  );
}

export type RecipeFlags = Partial<
  Pick<RecipeOut, "is_favorited" | "is_in_shopping_cart">
>;

/** Патч флагов для мутаций, отвечающих без тела (removeFavorite и т.п.). */
export function patchRecipeFlags(
  client: QueryClient,
  recipeId: number,
  flags: RecipeFlags,
): void {
  client.setQueryData<RecipeOut>(queryKeys.recipe(recipeId), (old) =>
    old === undefined ? undefined : { ...old, ...flags },
  );
  client.setQueriesData<PaginatedRecipeOut>(
    { queryKey: ["recipes"] },
    (old) =>
      old === undefined
        ? undefined
        : {
            ...old,
            page: {
              ...old.page,
              object_list: old.page.object_list.map((recipe) =>
                recipe.id === recipeId ? { ...recipe, ...flags } : recipe,
              ),
            },
          },
  );
}

/** Подписка/отписка: карточка, профиль автора, список подписок. */
export function applySubscriptionChange(
  client: QueryClient,
  recipeId: number,
  authorId: number,
  isSubscribed: boolean,
): void {
  client.setQueryData<RecipeOut>(queryKeys.recipe(recipeId), (old) =>
    old === undefined
      ? undefined
      : {
          ...old,
          author: { ...old.author, is_subscribed: isSubscribed },
        },
  );
  client.setQueryData<UserPublicOut>(queryKeys.user(authorId), (old) =>
    old === undefined ? undefined : { ...old, is_subscribed: isSubscribed },
  );
  void client.invalidateQueries({ queryKey: ["subscriptions"] });
}
