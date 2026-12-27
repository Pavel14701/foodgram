import { useMutation, useQuery } from "@tanstack/react-query";
import { useContext, useEffect, useState } from "react";
import type { ReactElement } from "react";
import { useNavigate, useParams } from "react-router";
import cn from "classnames";
import { api } from "../../api";
import { NotFoundError } from "../../api";
import type { components } from "../../api/generated/types";
import { getErrorMessage } from "../../configs/errors";
import {
  applySubscriptionChange,
  queryKeys,
  STALE,
} from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import {
  Button,
  EmailSettings,
  ErrorText,
  Icons,
  RecipesList,
  Title,
} from "../../components";
import { AuthContext, UserContext } from "../../contexts";
import DefaultImage from "../../images/userpic-icon.jpg";
import styles from "../pages.module.scss";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

export interface UserProps {
  updateOrders: (add: boolean) => void;
  loggedIn?: boolean | null | undefined;
  onProfileUpdate?: ((patch: Partial<UserPrivateOut>) => void) | undefined;
}

export function User({
  updateOrders,
  onProfileUpdate,
}: UserProps): ReactElement {
  const { id } = useParams();
  const navigate = useNavigate();
  const userContext = useContext(UserContext);
  const authContext = useContext(AuthContext);
  const [mutationError, setMutationError] = useState("");

  const userId = Number(id ?? "");

  const userQuery = useQuery({
    queryKey: queryKeys.user(userId),
    queryFn: () => api.users.getUser(userId),
    staleTime: STALE.user,
    retry: (failureCount, error) =>
      !(error instanceof NotFoundError) && failureCount < 1,
  });

  useEffect(() => {
    if (userQuery.error instanceof NotFoundError) {
      void navigate("/not-found");
    }
  }, [userQuery.error, navigate]);

  const subscribeMutation = useMutation({
    mutationFn: (toSubscribe: boolean): Promise<unknown> =>
      toSubscribe
        ? api.subscriptions.subscribe(userId)
        : api.subscriptions.unsubscribe(userId),
    onSuccess: (_updated, toSubscribe) => {
      applySubscriptionChange(queryClient, userId, userId, toSubscribe);
      setMutationError("");
    },
    onError: (error: unknown) => {
      setMutationError(getErrorMessage(error));
    },
  });

  const user = userQuery.data ?? null;
  const subscribed = user?.is_subscribed === true;

  const title = user
    ? `${user.first_name} ${user.last_name}`
    : "Страница пользователя";

  const header = (
    <div className={styles.titleTextBox}>
      <div className={styles.user}>
        <div
          className={styles.userAvatar}
          style={{
            backgroundImage: `url(${user?.avatar ?? DefaultImage})`,
          }}
        />
        <Title
          className={cn(styles.titleText)}
          title={user ? `${user.first_name} ${user.last_name}` : ""}
        />
      </div>

      {/* Кнопка только когда профиль и текущий юзер известны: пока
          user === null, свой профиль мелькал "Подписаться на автора". */}
      {authContext &&
        user !== null &&
        userContext.id !== undefined &&
        userContext.id !== user.id && (
          <Button
            className={cn(styles.buttonSubscribe, {
              [styles.buttonSubscribeActive]: subscribed,
            })}
            modifier={subscribed ? "style_dark" : "style_light"}
            clickHandler={() => {
              subscribeMutation.mutate(!subscribed);
            }}
          >
            <Icons.AddUser />{" "}
            {subscribed ? "Отписаться от автора" : "Подписаться на автора"}
          </Button>
        )}
      {mutationError !== "" && <ErrorText>{mutationError}</ErrorText>}
      {/* Личный кабинет (свой профиль): статус почты, повторное письмо,
          переключатель рассылок. На чужом профиле блока нет. */}
      {authContext &&
        user !== null &&
        userContext.id !== undefined &&
        userContext.id === user.id && (
          <EmailSettings onProfileUpdate={onProfileUpdate} />
        )}
    </div>
  );

  return (
    <RecipesList
      title={title}
      author={user?.id}
      isReady={user !== null}
      header={header}
      updateOrders={updateOrders}
    />
  );
}

export default User;
