import { useState } from "react";
import type { ReactElement } from "react";
import { Button } from "../button";
import { LinkComponent } from "../link";
import { Popup } from "../popup";
import type { components } from "../../api/generated/types";
import DefaultImage from "../../images/userpic-icon.jpg";
import styles from "../subscription.module.scss";

type RecipeShortOut = components["schemas"]["RecipeShortOut"];

function countForm(
  count: number,
  titles: readonly [string, string, string],
): string {
  const absoluteCount = Math.abs(count);
  if (Number.isInteger(absoluteCount)) {
    const cases: Record<number, number> = {
      0: 2,
      1: 1,
      2: 1,
      3: 1,
      4: 1,
      5: 2,
    };
    const lastDigit = absoluteCount % 10;
    const lastTwo = absoluteCount % 100;
    const index = lastTwo > 4 && lastTwo < 20 ? 2 : (cases[lastDigit] ?? 1);
    return titles[index] ?? titles[1];
  }
  return titles[1];
}

export interface SubscriptionProps {
  id: number;
  first_name: string;
  last_name: string;
  recipes_count: number;
  recipes: readonly RecipeShortOut[];
  avatar?: string | null | undefined;
  email?: string | undefined;
  username?: string | undefined;
  is_subscribed?: boolean | undefined;
  removeSubscription: (args: { id: number; callback?: () => void }) => void;
}

export function Subscription({
  first_name,
  last_name,
  removeSubscription,
  recipes_count,
  id,
  recipes,
  avatar,
}: SubscriptionProps): ReactElement {
  const shouldShowButton = recipes_count > 3;
  const moreRecipes = recipes_count - 3;
  const [toDelete, setToDelete] = useState(false);

  return (
    <div className={styles.subscription}>
      {toDelete && (
        <Popup
          title="Вы уверены, что хотите отписаться?"
          onSubmit={() => {
            removeSubscription({
              id,
              callback: () => {
                setToDelete(false);
              },
            });
          }}
          onClose={() => {
            setToDelete(false);
          }}
        />
      )}
      <div className={styles.subscriptionHeader}>
        <h2 className={styles.subscriptionTitle}>
          <div
            className={styles.subscriptionAvatar}
            style={{
              backgroundImage: `url(${avatar ?? DefaultImage})`,
            }}
          />
          <LinkComponent
            className={styles.subscriptionRecipeLink}
            href={`/user/${String(id)}`}
            title={`${first_name} ${last_name}`}
          />
        </h2>
      </div>
      <div className={styles.subscriptionBody}>
        <ul className={styles.subscriptionItems}>
          {recipes.map((recipe) => {
            return (
              <li className={styles.subscriptionItem} key={recipe.id}>
                <LinkComponent
                  className={styles.subscriptionRecipeLink}
                  href={`/recipes/${String(recipe.id)}`}
                  title={
                    <div className={styles.subscriptionRecipe}>
                      <img
                        src={recipe.image}
                        alt={recipe.name}
                        className={styles.subscriptionRecipeImage}
                      />
                      <h3 className={styles.subscriptionRecipeTitle}>
                        {recipe.name}
                      </h3>
                      <p className={styles.subscriptionRecipeText}>
                        {recipe.cooking_time} мин.
                      </p>
                    </div>
                  }
                />
              </li>
            );
          })}
          {shouldShowButton && (
            <li className={styles.subscriptionMore}>
              <LinkComponent
                className={styles.subscriptionLink}
                title={`Еще ${String(moreRecipes)} ${countForm(moreRecipes, [
                  "рецепт",
                  "рецепта",
                  "рецептов",
                ])}...`}
                href={`/user/${String(id)}`}
              />
            </li>
          )}
        </ul>
      </div>
      <div className={styles.subscriptionFooter}>
        <Button
          className={styles.subscriptionButton}
          clickHandler={() => {
            setToDelete(true);
          }}
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="16"
            height="20"
            viewBox="0 0 16 20"
            fill="none"
          >
            <path
              d="M14 10H2"
              stroke="black"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          Отписаться
        </Button>
      </div>
    </div>
  );
}

export default Subscription;
