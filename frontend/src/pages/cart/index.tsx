import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { ReactElement } from "react";
import { api } from "../../api";
import {
  Button,
  Container,
  ErrorText,
  Main,
  PurchaseList,
  Title,
} from "../../components";
import { getErrorMessage } from "../../configs/errors";
import {
  invalidateFlagDependentQueries,
  patchRecipeFlags,
  queryKeys,
  STALE,
} from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import styles from "../pages.module.scss";

export interface CartProps {
  updateOrders: (add: boolean) => void;
  orders: number;
  loggedIn?: boolean | null | undefined;
}

export function Cart({ updateOrders, orders }: CartProps): ReactElement {
  const [error, setError] = useState("");

  const cartQuery = useQuery({
    queryKey: queryKeys.cart(),
    queryFn: () =>
      // Корзина показывает весь список без пагинации: догружаем все
      // страницы через listRecipesAll (контракт ограничивает limit <= 100).
      api.recipes.listRecipesAll({ is_in_shopping_cart: 1 }),
    staleTime: STALE.cart,
  });

  const removeFromCartMutation = useMutation({
    mutationFn: ({
      recipeId,
    }: {
      recipeId: number;
      callback?: (() => void) | undefined;
    }): Promise<{ recipeId: number }> =>
      api.recipes.removeFromShoppingCart(recipeId).then(() => ({ recipeId })),
    onSuccess: ({ recipeId }, { callback }) => {
      const removed = cartQuery.data?.page.object_list.find(
        (recipe) => recipe.id === recipeId,
      );
      if (removed !== undefined) {
        // removeFromShoppingCart отвечает без тела: флаг правим локально.
        // patchRecipeFlags, а не полная замена: строка корзины (RecipeListOut)
        // не содержит attachments, которыми детальный кэш затирать нельзя.
        patchRecipeFlags(queryClient, recipeId, {
          is_in_shopping_cart: false,
        });
      }
      invalidateFlagDependentQueries(queryClient, {
        is_in_shopping_cart: false,
      });
      updateOrders(false);
      setError("");
      callback?.();
    },
    onError: (requestError: unknown) => {
      setError(getErrorMessage(requestError));
    },
  });

  const downloadDocument = (): void => {
    void api.recipes
      .downloadShoppingCart()
      .then(({ blob, filename }) => {
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = filename === "" ? "shopping-list.txt" : filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(url);
        setError("");
      })
      .catch((requestError: unknown) => {
        setError(getErrorMessage(requestError));
      });
  };

  const recipes = cartQuery.data?.page.object_list ?? [];

  return (
    <Main>
      <Container className={styles.container}>
        <title>Список покупок</title>
        <meta name="description" content="Фудграм - Список покупок" />
        <meta property="og:title" content="Список покупок" />
        <div className={styles.cart}>
          <Title title="Список покупок" />
          {cartQuery.error !== null && (
            <ErrorText>{getErrorMessage(cartQuery.error)}</ErrorText>
          )}
          {error !== "" && <ErrorText>{error}</ErrorText>}
          <PurchaseList
            orders={recipes}
            handleRemoveFromCart={({ id, callback }) => {
              removeFromCartMutation.mutate({ recipeId: id, callback });
            }}
            updateOrders={updateOrders}
          />
          {recipes.length === 0 && cartQuery.isSuccess && (
            <p className={styles.empty}>В списке покупок пока пусто</p>
          )}
          {orders > 0 && (
            <Button modifier="style_dark" clickHandler={downloadDocument}>
              Скачать список
            </Button>
          )}
        </div>
      </Container>
    </Main>
  );
}

export default Cart;
