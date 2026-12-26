import type { ReactElement } from "react";
import { Subscription } from "../subscription";
import type { components } from "../../api/generated/types";
import styles from "../subscription.module.scss";

type UserWithRecipesPublicOut =
  components["schemas"]["UserWithRecipesPublicOut"];

export interface SubscriptionListProps {
  subscriptions: readonly UserWithRecipesPublicOut[];
  removeSubscription: (args: { id: number; callback?: () => void }) => void;
}

export function SubscriptionList({
  subscriptions,
  removeSubscription,
}: SubscriptionListProps): ReactElement {
  return (
    <div className={styles.subscriptionList}>
      {subscriptions.map((subscription) => (
        <Subscription
          key={subscription.id}
          removeSubscription={removeSubscription}
          {...subscription}
        />
      ))}
    </div>
  );
}

export default SubscriptionList;
