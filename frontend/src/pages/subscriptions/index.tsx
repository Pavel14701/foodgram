import {
  useMutation,
  useQuery,
  keepPreviousData,
} from "@tanstack/react-query";
import { useState } from "react";
import type { ReactElement } from "react";
import { api } from "../../api";
import {
  Container,
  ErrorText,
  Main,
  Pagination,
  SubscriptionList,
  Title,
} from "../../components";
import { getErrorMessage } from "../../configs/errors";
import { queryKeys, STALE } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import styles from "../pages.module.scss";

export interface SubscriptionsProps {
  loggedIn?: boolean | null | undefined;
}

export function Subscriptions(): ReactElement {
  const [subscriptionsPage, setSubscriptionsPage] = useState(1);
  const [mutationError, setMutationError] = useState("");

  const subscriptionsQuery = useQuery({
    queryKey: queryKeys.subscriptions(subscriptionsPage),
    queryFn: () =>
      api.subscriptions.listSubscriptions({
        page: subscriptionsPage,
        limit: 6,
        recipes_limit: 3,
      }),
    placeholderData: keepPreviousData,
    staleTime: STALE.subscriptions,
  });

  const removeSubscriptionMutation = useMutation({
    mutationFn: ({
      authorId,
    }: {
      authorId: number;
      callback?: (() => void) | undefined;
    }): Promise<{ authorId: number }> =>
      api.subscriptions.unsubscribe(authorId).then(() => ({ authorId })),
    onSuccess: (_result, { authorId, callback }) => {
      void queryClient.invalidateQueries({ queryKey: ["subscriptions"] });
      void queryClient.invalidateQueries({
        queryKey: queryKeys.user(authorId),
      });
      setMutationError("");
      callback?.();
    },
    onError: (requestError: unknown) => {
      setMutationError(getErrorMessage(requestError));
    },
  });

  const subscriptions = subscriptionsQuery.data?.page.object_list ?? [];
  const subscriptionsCount = subscriptionsQuery.data?.count ?? 0;

  return (
    <Main>
      <Container>
        <title>Мои подписки</title>
        <meta name="description" content="Фудграм - Мои подписки" />
        <meta property="og:title" content="Мои подписки" />
        <Title title="Мои подписки" />
        {subscriptionsQuery.error !== null && (
          <ErrorText>{getErrorMessage(subscriptionsQuery.error)}</ErrorText>
        )}
        {mutationError !== "" && <ErrorText>{mutationError}</ErrorText>}
        <SubscriptionList
          subscriptions={subscriptions}
          removeSubscription={({ id, callback }) => {
            removeSubscriptionMutation.mutate({ authorId: id, callback });
          }}
        />
        {subscriptions.length === 0 && subscriptionsQuery.isSuccess && (
          <p className={styles.empty}>Вы ещё ни на кого не подписаны</p>
        )}
        <Pagination
          count={subscriptionsCount}
          limit={6}
          page={subscriptionsPage}
          onPageChange={setSubscriptionsPage}
        />
      </Container>
    </Main>
  );
}

export default Subscriptions;
