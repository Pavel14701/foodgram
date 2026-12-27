import { useMutation, useQuery } from "@tanstack/react-query";
import { useContext, useEffect, useState } from "react";
import type { CSSProperties, ReactElement } from "react";
import { useNavigate, useParams } from "react-router";
import { Container, ErrorText, Main, Notification } from "../../components";
import { AuthContext, UserContext } from "../../contexts";
import { api } from "../../api";
import type { components } from "../../api/generated/types";
import { NotFoundError } from "../../api";
import { getErrorMessage } from "../../configs/errors";
import {
  applyRecipeUpdate,
  applySubscriptionChange,
  invalidateFlagDependentQueries,
  patchRecipeFlags,
  queryKeys,
  STALE,
} from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import { formatIngredientVariants } from "../../utils/ingredients";
import { blockViewsFromOuts } from "../../utils/recipe-blocks";
import { SingleCardView } from "./single-card-view";

/** add* возвращают RecipeOut, remove*: 204 без тела. */
type RecipeOutLike = components["schemas"]["RecipeOut"] | undefined;

export interface SingleCardProps {
  updateOrders: (add: boolean) => void;
  loggedIn?: boolean | null | undefined;
}

export function SingleCard({ updateOrders }: SingleCardProps): ReactElement {
  const [notificationPosition, setNotificationPosition] = useState("-100%");
  const [notificationError, setNotificationError] = useState({
    text: "",
    position: "-100%",
  });
  const [mutationError, setMutationError] = useState("");
  const authContext = useContext(AuthContext);
  const userContext = useContext(UserContext);
  const { id } = useParams();
  const navigate = useNavigate();

  const recipeId = Number(id ?? "");

  const recipeQuery = useQuery({
    queryKey: queryKeys.recipe(recipeId),
    queryFn: () => api.recipes.getRecipe(recipeId),
    staleTime: STALE.recipe,
    retry: (failureCount, error) =>
      !(error instanceof NotFoundError) && failureCount < 1,
  });

  useEffect(() => {
    if (recipeQuery.error instanceof NotFoundError) {
      void navigate("/not-found");
    }
  }, [recipeQuery.error, navigate]);

  const likeMutation = useMutation({
    mutationFn: (toLike: boolean): Promise<RecipeOutLike> =>
      toLike
        ? api.recipes.addFavorite(recipeId)
        : api.recipes.removeFavorite(recipeId).then(() => undefined),
    onSuccess: (updated, toLike) => {
      if (updated === undefined) {
        patchRecipeFlags(queryClient, recipeId, { is_favorited: toLike });
      } else {
        applyRecipeUpdate(queryClient, updated);
      }
      invalidateFlagDependentQueries(queryClient, { is_favorited: toLike });
      setMutationError("");
    },
    onError: (error: unknown) => {
      setMutationError(getErrorMessage(error));
    },
  });

  const addToCartMutation = useMutation({
    mutationFn: (toAdd: boolean): Promise<RecipeOutLike> =>
      toAdd
        ? api.recipes.addToShoppingCart(recipeId)
        : api.recipes.removeFromShoppingCart(recipeId).then(() => undefined),
    onSuccess: (updated, toAdd) => {
      if (updated === undefined) {
        patchRecipeFlags(queryClient, recipeId, {
          is_in_shopping_cart: toAdd,
        });
      } else {
        applyRecipeUpdate(queryClient, updated);
      }
      invalidateFlagDependentQueries(queryClient, {
        is_in_shopping_cart: toAdd,
      });
      updateOrders(toAdd);
      setMutationError("");
    },
    onError: (error: unknown) => {
      setMutationError(getErrorMessage(error));
    },
  });

  const subscribeMutation = useMutation({
    mutationFn: ({
      authorId,
      toSubscribe,
    }: {
      authorId: number;
      toSubscribe: boolean;
    }): Promise<unknown> =>
      toSubscribe
        ? api.subscriptions.subscribe(authorId)
        : api.subscriptions.unsubscribe(authorId),
    onSuccess: (_updated, { authorId, toSubscribe }) => {
      applySubscriptionChange(queryClient, recipeId, authorId, toSubscribe);
      setMutationError("");
    },
    onError: (error: unknown) => {
      setMutationError(getErrorMessage(error));
    },
  });

  const handleCopyLink = (): void => {
    void api.recipes
      .getRecipeLink(recipeId)
      .then(({ link }) => {
        navigator.clipboard
          .writeText(link)
          .then(() => {
            setNotificationPosition("40px");
            setTimeout(() => {
              setNotificationPosition("-100%");
            }, 3000);
          })
          .catch(() => {
            /**
             * В Safari не работает запись в буфер внутри асинхронного запроса,
             * поэтому добавил отдельную плашку на этот случай
             */
            setNotificationError({
              text: `Ваша ссылка: ${link}`,
              position: "40px",
            });
          });
      })
      .catch((error: unknown) => {
        setMutationError(getErrorMessage(error));
      });
  };

  const handleErrorClose = (): void => {
    setNotificationError((prev) => ({ ...prev, position: "-100%" }));
  };

  const recipe = recipeQuery.data ?? null;

  if (recipe === null) {
    return (
      <Main>
        <Container>
          {recipeQuery.error !== null &&
            !(recipeQuery.error instanceof NotFoundError) && (
              <ErrorText>{getErrorMessage(recipeQuery.error)}</ErrorText>
            )}
        </Container>
      </Main>
    );
  }

  const {
    author,
    image,
    tags,
    cooking_time,
    name,
    ingredients,
    is_favorited,
    is_in_shopping_cart,
  } = recipe;

  const notificationStyle: CSSProperties = { right: notificationPosition };

  return (
    <Main>
      <title>{name}</title>
      <meta name="description" content={`Фудграм - ${name}`} />
      <meta property="og:title" content={name} />
      <Container>
        <SingleCardView
          mode="page"
          image={image}
          name={name}
          author={{
            id: author.id,
            name: `${author.first_name} ${author.last_name}`,
            avatar: author.avatar ?? null,
          }}
          tags={tags}
          cookingTime={cooking_time}
          ingredientLines={ingredients.map((ingredient) =>
            ingredient.alternatives.length > 0
              ? formatIngredientVariants(ingredient)
              : `${ingredient.name} - ${String(ingredient.amount)} ${ingredient.measurement_unit}`,
          )}
          blocks={blockViewsFromOuts(recipe.blocks)}
          actions={{
            onCopyLink: handleCopyLink,
            showFavorite: Boolean(authContext),
            isFavorited: is_favorited,
            onToggleFavorite: () => {
              likeMutation.mutate(!is_favorited);
            },
            showCart: Boolean(authContext),
            isInShoppingCart: is_in_shopping_cart,
            onToggleCart: () => {
              addToCartMutation.mutate(!is_in_shopping_cart);
            },
            showSubscribe:
              Boolean(authContext) && userContext.id !== author.id,
            isSubscribed: author.is_subscribed,
            onToggleSubscribe: () => {
              subscribeMutation.mutate({
                authorId: author.id,
                toSubscribe: !author.is_subscribed,
              });
            },
            editHref:
              authContext && userContext.id === author.id
                ? `/recipes/${String(recipeId)}/edit`
                : null,
          }}
        />
        {mutationError !== "" && <ErrorText>{mutationError}</ErrorText>}
        <Notification text="Ссылка скопирована" style={notificationStyle} />
        <Notification
          text={notificationError.text}
          style={{ right: notificationError.position }}
          onClose={handleErrorClose}
        />
      </Container>
    </Main>
  );
}

export default SingleCard;
