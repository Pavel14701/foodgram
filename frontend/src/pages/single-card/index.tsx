import { useMutation, useQuery } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeSanitize from "rehype-sanitize";
import { useContext, useEffect, useState } from "react";
import type { CSSProperties, ReactElement } from "react";
import { useNavigate, useParams } from "react-router";
import { Tooltip } from "react-tooltip";
import "react-tooltip/dist/react-tooltip.css";
import cn from "classnames";
import {
  Button,
  Container,
  ErrorText,
  Icons,
  LinkComponent,
  Main,
  Notification,
  RecipeAttachments,
  TagsContainer,
} from "../../components";
import { AuthContext, UserContext } from "../../contexts";
import { api } from "../../api";
import type { RecipeIngredientDetailOut } from "../../api";
import type { components } from "../../api/generated/types";
import { NotFoundError } from "../../api";
import { getErrorMessage } from "../../configs/errors";
import {
  applyRecipeUpdate,
  applySubscriptionChange,
  patchRecipeFlags,
  queryKeys,
  STALE,
} from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import { formatIngredientVariants } from "../../utils/ingredients";
import DefaultImage from "../../images/userpic-icon.jpg";
import styles from "./single-card.module.scss";

/** add* возвращают RecipeOut, remove* — 204 без тела. */
type RecipeOutLike = components["schemas"]["RecipeOut"] | undefined;

function Ingredients({
  ingredients,
}: {
  ingredients: RecipeIngredientDetailOut[];
}): ReactElement | null {
  if (ingredients.length === 0) {
    return null;
  }
  return (
    <div className={styles.ingredients}>
      <h3 className={styles.ingredients__title}>Ингредиенты:</h3>
      <ul className={styles.ingredients__list}>
        {ingredients.map((ingredient) => {
          const hasAlternatives = ingredient.alternatives.length > 0;
          return (
            <li
              key={`${String(ingredient.id)}${String(ingredient.amount)}${ingredient.measurement_unit}`}
              className={styles["ingredients__list-item"]}
            >
              {hasAlternatives
                ? formatIngredientVariants(ingredient)
                : `${ingredient.name} - ${String(ingredient.amount)} ${ingredient.measurement_unit}`}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/**
 * Описание рецепта. Текст рецепта — CommonMark (Markdown), поэтому рендерим
 * его через react-markdown + remark-gfm (таблицы, зачёркивания, чек-листы).
 * HTML в исходнике нейтрализуется rehype-sanitize (схема по умолчанию).
 */
function Description({
  description,
}: {
  description: string;
}): ReactElement | null {
  if (description === "") {
    return null;
  }
  return (
    <div className={styles.description}>
      <h3 className={styles.description__title}>Описание</h3>
      {/* react-markdown v10 не принимает className — оборачиваем в .recipeText */}
      <div className={styles.recipeText}>
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          rehypePlugins={[rehypeSanitize]}
        >
          {description}
        </ReactMarkdown>
      </div>
    </div>
  );
}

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
    text,
    is_favorited,
    is_in_shopping_cart,
  } = recipe;

  const notificationStyle: CSSProperties = { right: notificationPosition };

  return (
    <Main>
      <Container>
        <title>{name}</title>
        <meta name="description" content={`Фудграм - ${name}`} />
        <meta property="og:title" content={name} />
        <div className={styles["single-card"]}>
          <img
            src={image}
            alt={name}
            className={styles["single-card__image"]}
          />
          <div className={styles["single-card__info"]}>
            <div className={styles["single-card__header-info"]}>
              <h1 className={styles["single-card__title"]}>{name}</h1>
              <div className={styles.btnsBox}>
                <Button
                  modifier="style_none"
                  clickHandler={handleCopyLink}
                  className={cn(styles["single-card__save-button"])}
                  data-tooltip-id="tooltip-copy"
                  data-tooltip-content="Скопировать прямую ссылку на рецепт"
                  data-tooltip-place="top"
                >
                  <Icons.CopyLinkIcon />
                </Button>
                <Tooltip id="tooltip-copy" />
                {authContext && (
                  <>
                    <Button
                      modifier="style_none"
                      clickHandler={() => {
                        likeMutation.mutate(!is_favorited);
                      }}
                      className={cn(styles["single-card__save-button"], {
                        [styles["single-card__save-button_active"]]:
                          is_favorited,
                      })}
                      data-tooltip-id="tooltip-save"
                      data-tooltip-content={
                        is_favorited
                          ? "Удалить из избранного"
                          : "Добавить в избранное"
                      }
                      data-tooltip-place="bottom"
                    >
                      <Icons.LikeIcon />
                    </Button>
                    <Tooltip id="tooltip-save" />
                  </>
                )}
              </div>
            </div>

            <div className={styles["single-card__extra-info"]}>
              <TagsContainer tags={tags} />
              <p className={styles["single-card__text"]}>
                {cooking_time} мин.
              </p>
              <p className={styles["single-card__text_with_link"]}>
                <div className={styles["single-card__text"]}>
                  <div
                    className={styles["single-card__user-avatar"]}
                    style={{
                      backgroundImage: `url(${author.avatar ?? DefaultImage})`,
                    }}
                  />
                  <LinkComponent
                    title={`${author.first_name} ${author.last_name}`}
                    href={`/user/${String(author.id)}`}
                    className={styles["single-card__link"]}
                  />
                </div>
              </p>
              {userContext.id !== author.id && authContext && (
                <>
                  <Button
                    className={cn(
                      styles["single-card__button"],
                      styles["single-card__button_add-user"],
                      {
                        [styles["single-card__button_add-user_active"]]:
                          author.is_subscribed,
                      },
                    )}
                    modifier={
                      author.is_subscribed ? "style_dark" : "style_light"
                    }
                    clickHandler={() => {
                      subscribeMutation.mutate({
                        authorId: author.id,
                        toSubscribe: !author.is_subscribed,
                      });
                    }}
                    data-tooltip-id="tooltip-subscribe"
                    data-tooltip-content={
                      author.is_subscribed
                        ? "Отписаться от автора"
                        : "Подписаться на автора"
                    }
                    data-tooltip-place="bottom"
                  >
                    <Icons.AddUser />
                  </Button>
                  <Tooltip id="tooltip-subscribe" />
                </>
              )}
            </div>
            <div className={styles["single-card__buttons"]}>
              {authContext && (
                <Button
                  className={cn(
                    styles["single-card__button"],
                    styles["single-card__button_add-receipt"],
                  )}
                  modifier="style_dark"
                  clickHandler={() => {
                    addToCartMutation.mutate(!is_in_shopping_cart);
                  }}
                >
                  {is_in_shopping_cart ? (
                    <>
                      <Icons.CheckIcon />
                      Рецепт добавлен
                    </>
                  ) : (
                    <>
                      <Icons.PlusIcon /> Добавить в покупки
                    </>
                  )}
                </Button>
              )}
              {authContext && userContext.id === author.id && (
                <Button
                  href={`/recipes/${String(recipeId)}/edit`}
                  className={styles["single-card__edit"]}
                >
                  Редактировать рецепт
                </Button>
              )}
            </div>
            <Ingredients ingredients={ingredients} />
            <Description description={text} />
            <RecipeAttachments attachments={recipe.attachments} />
          </div>
        </div>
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
