import {
  keepPreviousData,
  useMutation,
  useQuery,
} from "@tanstack/react-query";
import { useState } from "react";
import type { ReactElement, ReactNode } from "react";
import { api } from "../api";
import type { components } from "../api/generated/types";
import { getErrorMessage } from "../configs/errors";
import {
  applyRecipeUpdate,
  patchRecipeFlags,
  queryKeys,
  STALE,
} from "../di/query-cache";
import type { RecipesQueryParams } from "../di/query-cache";
import { queryClient } from "../di/QueryProvider";
import { Card } from "./card";
import { CardList } from "./card-list";
import { CheckboxGroup } from "./checkbox-group";
import type { CheckboxItem } from "./checkbox-group";
import { Container } from "./container";
import { ErrorText } from "./error-text";
import { Main } from "./main";
import { Pagination } from "./pagination";
import { Title } from "./title";
import styles from "../pages/pages.module.scss";

type RecipeOut = components["schemas"]["RecipeOut"];

export interface RecipesListProps {
  title?: string | undefined;
  updateOrders: (add: boolean) => void;
  is_favorited?: 0 | 1 | undefined;
  author?: number | undefined;
  header?: ReactNode;
  isReady?: boolean | undefined;
}

export function RecipesList({
  title = "Рецепты",
  updateOrders,
  is_favorited,
  author,
  header,
  isReady = true,
}: RecipesListProps): ReactElement {
  const [recipesPage, setRecipesPage] = useState(1);
  const [disabledTagIds, setDisabledTagIds] = useState<ReadonlySet<number>>(
    () => new Set(),
  );
  const [mutationError, setMutationError] = useState("");

  const tagsQuery = useQuery({
    queryKey: queryKeys.tags(),
    queryFn: api.tags.listTags,
    staleTime: STALE.tags,
  });

  const activeSlugs = (tagsQuery.data ?? [])
    .filter((tag) => !disabledTagIds.has(tag.id))
    .map((tag) => tag.slug);

  const recipesParams: RecipesQueryParams = {
    page: recipesPage,
    tags: activeSlugs,
  };
  if (is_favorited !== undefined) {
    recipesParams.is_favorited = is_favorited;
  }
  if (author !== undefined) {
    recipesParams.author = author;
  }

  const recipesQuery = useQuery({
    queryKey: queryKeys.recipes(recipesParams),
    queryFn: () => api.recipes.listRecipes(recipesParams),
    placeholderData: keepPreviousData,
    enabled: isReady,
    staleTime: STALE.recipes,
  });

  const likeMutation = useMutation({
    mutationFn: ({
      id,
      toLike,
    }: {
      id: number;
      toLike: boolean;
    }): Promise<RecipeOut | undefined> =>
      toLike
        ? api.recipes.addFavorite(id)
        : api.recipes.removeFavorite(id).then(() => undefined),
    onSuccess: (updated, { id, toLike }) => {
      if (updated === undefined) {
        patchRecipeFlags(queryClient, id, { is_favorited: toLike });
      } else {
        applyRecipeUpdate(queryClient, updated);
      }
      setMutationError("");
    },
    onError: (error: unknown) => {
      setMutationError(getErrorMessage(error));
    },
  });

  const addToCartMutation = useMutation({
    mutationFn: ({
      id,
      toAdd,
    }: {
      id: number;
      toAdd: boolean;
      callback?: ((add: boolean) => void) | undefined;
    }): Promise<RecipeOut | undefined> =>
      toAdd
        ? api.recipes.addToShoppingCart(id)
        : api.recipes.removeFromShoppingCart(id).then(() => undefined),
    onSuccess: (updated, { id, toAdd, callback }) => {
      if (updated === undefined) {
        patchRecipeFlags(queryClient, id, {
          is_in_shopping_cart: toAdd,
        });
      } else {
        applyRecipeUpdate(queryClient, updated);
      }
      updateOrders(toAdd);
      callback?.(toAdd);
      setMutationError("");
    },
    onError: (error: unknown) => {
      setMutationError(getErrorMessage(error));
    },
  });

  const handleTagsChange = (tagId: number | string): void => {
    setRecipesPage(1);
    if (typeof tagId !== "number") {
      return;
    }
    setDisabledTagIds((prev) => {
      const next = new Set(prev);
      if (next.has(tagId)) {
        next.delete(tagId);
      } else {
        next.add(tagId);
      }
      return next;
    });
  };

  const recipes = recipesQuery.data?.page.object_list ?? [];
  const recipesCount = recipesQuery.data?.count ?? 0;

  const checkboxValues: CheckboxItem[] = (tagsQuery.data ?? []).map((tag) => ({
    id: tag.id,
    name: tag.name,
    value: !disabledTagIds.has(tag.id),
  }));

  return (
    <Main>
      <Container
        className={header !== undefined ? styles.container : undefined}
      >
        <title>{title}</title>
        <meta name="description" content={`Фудграм - ${title}`} />
        <meta property="og:title" content={title} />
        <div className={styles.title}>
          {header ?? <Title title={title} />}
          <CheckboxGroup
            values={checkboxValues}
            handleChange={handleTagsChange}
          />
        </div>
        {recipesQuery.error !== null && (
          <ErrorText>{getErrorMessage(recipesQuery.error)}</ErrorText>
        )}
        {mutationError !== "" && <ErrorText>{mutationError}</ErrorText>}
        {recipes.length > 0 && (
          <CardList>
            {recipes.map((card) => (
              <Card
                key={card.id}
                {...card}
                updateOrders={updateOrders}
                handleLike={(payload) => {
                  likeMutation.mutate(payload);
                }}
                handleAddToCart={(payload) => {
                  addToCartMutation.mutate(payload);
                }}
              />
            ))}
          </CardList>
        )}
        {recipes.length === 0 && recipesQuery.isSuccess && (
          <p className={styles.empty}>Здесь пока нет рецептов</p>
        )}
        <Pagination
          count={recipesCount}
          limit={6}
          page={recipesPage}
          onPageChange={setRecipesPage}
        />
      </Container>
    </Main>
  );
}

export default RecipesList;
