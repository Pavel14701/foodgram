import cn from "classnames";
import { useContext, useState } from "react";
import type { ReactElement } from "react";
import { Tooltip } from "react-tooltip";
import { AuthContext } from "../../contexts";
import { Button } from "../button";
import { Icons } from "../icons";
import { LinkComponent } from "../link";
import { Popup } from "../popup";
import { TagsContainer } from "../tags-container";
import type { components } from "../../api/generated/types";
import DefaultImage from "../../images/userpic-icon.jpg";
import styles from "../card.module.scss";

type TagOut = components["schemas"]["TagOut"];
type UserPublicOut = components["schemas"]["UserPublicOut"];

export interface CardProps {
  id: number;
  name?: string | undefined;
  image?: string | undefined;
  cooking_time?: number | undefined;
  is_favorited?: boolean | undefined;
  is_in_shopping_cart?: boolean | undefined;
  tags?: readonly TagOut[] | undefined;
  author?: Partial<UserPublicOut> | undefined;
  handleLike: (args: { id: number; toLike: boolean }) => void;
  handleAddToCart: (args: {
    id: number;
    toAdd: boolean;
    callback?: (add: boolean) => void;
  }) => void;
  updateOrders: (add: boolean) => void;
}

export function Card({
  name = "Без названия",
  id,
  image,
  is_favorited = false,
  is_in_shopping_cart = false,
  tags,
  cooking_time,
  author = {},
  handleLike,
  handleAddToCart,
  updateOrders,
}: CardProps): ReactElement {
  const authContext = useContext(AuthContext);
  const [toLogin, setToLogin] = useState(false);
  const [whiteSpaceValue, setWhiteSpaceValue] = useState<"nowrap" | "normal">(
    "nowrap",
  );

  return (
    <div className={styles.card}>
      {toLogin && (
        <Popup
          title={
            <>
              <LinkComponent href="/signin" title="Войдите" /> или{" "}
              <LinkComponent href="/signup" title="зарегистрируйтесь" />, чтобы
              сохранить рецепт
            </>
          }
          onClose={() => {
            setToLogin(false);
          }}
        />
      )}
      <TagsContainer tags={tags} className={styles.card__tag} limit={3} />

      <LinkComponent
        href={`/recipes/${String(id)}`}
        title={
          <div
            className={styles.card__image}
            style={{ backgroundImage: `url(${image ?? ""})` }}
          />
        }
      />
      <div className={styles.card__body}>
        <LinkComponent
          className={styles.card__title}
          href={`/recipes/${String(id)}`}
          title={name}
          style={{ whiteSpace: whiteSpaceValue }}
          onMouseEnter={() => {
            setWhiteSpaceValue("normal");
          }}
          onMouseLeave={() => {
            setWhiteSpaceValue("nowrap");
          }}
        />
        <div className={styles.card__data}>
          <div
            className={styles["card__author-image"]}
            style={{
              backgroundImage: `url(${author.avatar ?? DefaultImage})`,
            }}
          />
          <div className={styles.card__author}>
            <LinkComponent
              href={`/user/${String(author.id)}`}
              title={`${author.first_name ?? ""} ${author.last_name ?? ""}`}
              className={styles.card__link}
            />
          </div>
          <div className={styles.card__time}>{cooking_time} мин.</div>
        </div>
        <div className={styles.card__controls}>
          <Button
            className={styles.card__add}
            clickHandler={() => {
              if (!authContext) {
                setToLogin(true);
                return;
              }
              handleAddToCart({
                id,
                toAdd: !is_in_shopping_cart,
                callback: updateOrders,
              });
            }}
          >
            {is_in_shopping_cart ? (
              <>
                <Icons.CheckIcon />В списке покупок
              </>
            ) : (
              <>
                <Icons.PlusIcon /> Добавить в покупки
              </>
            )}
          </Button>

          <Button
            modifier="style_none"
            clickHandler={() => {
              if (!authContext) {
                setToLogin(true);
                return;
              }
              handleLike({ id, toLike: !is_favorited });
            }}
            className={cn(styles["card__save-button"], {
              [styles["card__save-button_active"]]: is_favorited,
            })}
            aria-label={
              is_favorited ? "Удалить из избранного" : "Добавить в избранное"
            }
            data-tooltip-id={String(id)}
            data-tooltip-content={
              is_favorited ? "Удалить из избранного" : "Добавить в избранное"
            }
            data-tooltip-place="bottom"
          >
            <Icons.LikeIcon />
          </Button>
          <Tooltip id={id.toString()} />
        </div>
      </div>
    </div>
  );
}

export default Card;
