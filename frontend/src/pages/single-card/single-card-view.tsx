import cn from "classnames";
import type { CSSProperties, ReactElement } from "react";
import { Tooltip } from "react-tooltip";
import "react-tooltip/dist/react-tooltip.css";
import { Button } from "../../components/button";
import { Icons } from "../../components/icons";
import { LinkComponent } from "../../components/link";
import { RecipeBlocks } from "../../components/recipe-blocks";
import { TagsContainer } from "../../components/tags-container";
import type { RecipeBlockView } from "../../utils/recipe-blocks";
import DefaultImage from "../../images/userpic-icon.jpg";
import styles from "./single-card.module.scss";

/**
 * Презентационная часть страницы рецепта: grid-шапка (обложка, название,
 * автор, теги, время, ингредиенты) + поток блоков. Используется в двух
 * режимах: страница рецепта (mode="page", мутации через props.actions) и
 * полноэкранный предпросмотр формы (mode="preview": та же разметка и те же
 * классы, но без кнопок-мутаций и без перехода на автора), чтобы
 * предпросмотр был попиксельно равен опубликованной странице.
 */

export type SingleCardViewMode = "page" | "preview";

export interface SingleCardViewAuthor {
  id: number;
  /** "Имя Фамилия": на странице это ссылка на автора, в превью: текст. */
  name: string;
  avatar: string | null;
}

export interface SingleCardViewTag {
  id: number;
  name: string;
}

/**
 * Мутации страницы и их состояние. Передаётся только при mode="page";
 * в предпросмотре actions не передаётся: кнопки "в избранное"/"в покупки"/
 * подписка/копирование ссылки не рендерятся.
 */
export interface SingleCardViewActions {
  onCopyLink: () => void;
  showFavorite: boolean;
  isFavorited: boolean;
  onToggleFavorite: () => void;
  showCart: boolean;
  isInShoppingCart: boolean;
  onToggleCart: () => void;
  showSubscribe: boolean;
  isSubscribed: boolean;
  onToggleSubscribe: () => void;
  /** "Редактировать рецепт": только у владельца; null -> кнопки нет. */
  editHref: string | null;
}

export interface SingleCardViewProps {
  mode: SingleCardViewMode;
  /** Обложка: url файла или object URL черновика; null -> обложки нет. */
  image: string | null;
  name: string;
  author: SingleCardViewAuthor;
  tags: readonly SingleCardViewTag[];
  cookingTime: number;
  /** Строки ингредиентов (сольные и сгруппированные) как на странице. */
  ingredientLines: readonly string[];
  blocks: readonly RecipeBlockView[];
  actions?: SingleCardViewActions | undefined;
}

/** Ингредиенты: тот же подкомпонент, что рендерит страница рецепта. */
function Ingredients({
  lines,
}: {
  lines: readonly string[];
}): ReactElement | null {
  if (lines.length === 0) {
    return null;
  }
  return (
    <div className={styles.ingredients}>
      <h3 className={styles.ingredients__title}>Ингредиенты:</h3>
      <ul className={styles.ingredients__list}>
        {lines.map((line, position) => (
          <li
            key={`${String(position)}-${line}`}
            className={styles["ingredients__list-item"]}
          >
            {line}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function SingleCardView({
  mode,
  image,
  name,
  author,
  tags,
  cookingTime,
  ingredientLines,
  blocks,
  actions,
}: SingleCardViewProps): ReactElement {
  const pageMode = mode === "page" && actions !== undefined;
  const avatarStyle: CSSProperties = {
    backgroundImage: `url(${author.avatar ?? DefaultImage})`,
  };

  return (
    <div className={styles["single-card"]}>
      <div className={styles["single-card__header"]}>
        {image !== null && image !== "" && (
          <img
            src={image}
            alt={name}
            className={styles["single-card__image"]}
          />
        )}
        <div className={styles["single-card__info"]}>
          <div className={styles["single-card__header-info"]}>
            <h1 className={styles["single-card__title"]}>{name}</h1>
            {pageMode && (
              <div className={styles.btnsBox}>
                <Button
                  modifier="style_none"
                  clickHandler={actions.onCopyLink}
                  className={cn(styles["single-card__save-button"])}
                  aria-label="Скопировать ссылку на рецепт"
                  data-tooltip-id="tooltip-copy"
                  data-tooltip-content="Скопировать прямую ссылку на рецепт"
                  data-tooltip-place="top"
                >
                  <Icons.CopyLinkIcon />
                </Button>
                <Tooltip id="tooltip-copy" />
                {actions.showFavorite && (
                  <>
                    <Button
                      modifier="style_none"
                      clickHandler={actions.onToggleFavorite}
                      className={cn(styles["single-card__save-button"], {
                        [styles["single-card__save-button_active"]]:
                          actions.isFavorited,
                      })}
                      aria-label={
                        actions.isFavorited
                          ? "Удалить из избранного"
                          : "Добавить в избранное"
                      }
                      data-tooltip-id="tooltip-save"
                      data-tooltip-content={
                        actions.isFavorited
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
            )}
          </div>

          <div className={styles["single-card__extra-info"]}>
            <TagsContainer
              tags={tags}
              className={styles["single-card__tags"]}
            />
            <p className={styles["single-card__text"]}>{cookingTime} мин.</p>
            <div className={styles["single-card__text_with_link"]}>
              <div className={styles["single-card__text"]}>
                <div
                  className={styles["single-card__user-avatar"]}
                  style={avatarStyle}
                />
                {pageMode ? (
                  <LinkComponent
                    title={author.name}
                    href={`/user/${String(author.id)}`}
                    className={styles["single-card__link"]}
                  />
                ) : (
                  // В превью автор: не ссылка: рецепт ещё не опубликован
                  <span className={styles["single-card__link"]}>
                    {author.name}
                  </span>
                )}
              </div>
            </div>
            {pageMode && actions.showSubscribe && (
              <>
                <Button
                  className={cn(
                    styles["single-card__button"],
                    styles["single-card__button_add-user"],
                    {
                      [styles["single-card__button_add-user_active"]]:
                        actions.isSubscribed,
                    },
                  )}
                  modifier={
                    actions.isSubscribed ? "style_dark" : "style_light"
                  }
                  clickHandler={actions.onToggleSubscribe}
                  aria-label={
                    actions.isSubscribed
                      ? "Отписаться от автора"
                      : "Подписаться на автора"
                  }
                  data-tooltip-id="tooltip-subscribe"
                  data-tooltip-content={
                    actions.isSubscribed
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
          {pageMode && (actions.showCart || actions.editHref !== null) && (
            <div className={styles["single-card__buttons"]}>
              {actions.showCart && (
                <Button
                  className={cn(
                    styles["single-card__button"],
                    styles["single-card__button_add-receipt"],
                  )}
                  modifier="style_dark"
                  clickHandler={actions.onToggleCart}
                >
                  {actions.isInShoppingCart ? (
                    <>
                      <Icons.CheckIcon />В списке покупок
                    </>
                  ) : (
                    <>
                      <Icons.PlusIcon /> Добавить в покупки
                    </>
                  )}
                </Button>
              )}
              {actions.editHref !== null && (
                <Button
                  href={actions.editHref}
                  className={styles["single-card__edit"]}
                >
                  Редактировать рецепт
                </Button>
              )}
            </div>
          )}
          <Ingredients lines={ingredientLines} />
        </div>
      </div>
      {/* Контент рецепта: юзерские блоки (text/image/video/video_link/gallery)
          потоком по порядку order; шапка (обложка, название, теги, время,
          автор, ингредиенты): фиксированная двухколоночная секция, а блоки
          идут ниже во всю ширину контейнера, от края обложки до края
          контентной колонки. */}
      <div className={styles["single-card__blocks"]}>
        <RecipeBlocks views={blocks} />
      </div>
    </div>
  );
}
