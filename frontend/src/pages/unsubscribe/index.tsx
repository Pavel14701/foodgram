import { useContext, useEffect, useRef, useState } from "react";
import type { ReactElement } from "react";
import { useSearchParams } from "react-router";
import { api, authToken } from "../../api";
import type { components } from "../../api/generated/types";
import { Button, Container, Main } from "../../components";
import { getErrorMessage } from "../../configs/errors";
import { AuthContext, UserContext } from "../../contexts";
import { patchMeProfile } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import styles from "../email-status.module.scss";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];
type PageStatus = "loading" | "success" | "error" | "incomplete";

export interface UnsubscribeProps {
  onProfileUpdate?: ((patch: Partial<UserPrivateOut>) => void) | undefined;
}

export function Unsubscribe({
  onProfileUpdate,
}: UnsubscribeProps): ReactElement {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const authContext = useContext(AuthContext);
  const userContext = useContext(UserContext);
  const [status, setStatus] = useState<PageStatus>(
    token === "" ? "incomplete" : "loading",
  );
  const [errorMessage, setErrorMessage] = useState("");
  // StrictMode дважды монтирует эффект: POST не дублируем.
  const requested = useRef(false);

  useEffect(() => {
    if (token === "" || requested.current) {
      return;
    }
    requested.current = true;
    // Ответ всегда 204: даже для мусорного токена: существование
    // подписки не раскрывается.
    api.mailings
      .unsubscribe({ token })
      .then(() => {
        setStatus("success");
        if (authToken.get() !== null) {
          patchMeProfile(queryClient, { mailouts_enabled: false });
          onProfileUpdate?.({ mailouts_enabled: false });
        }
      })
      .catch((error: unknown) => {
        setStatus("error");
        setErrorMessage(getErrorMessage(error));
      });
  }, [token, onProfileUpdate]);

  const profileHref =
    userContext.id !== undefined
      ? `/user/${String(userContext.id)}`
      : undefined;

  return (
    <Main withBG asFlex>
      <Container className={styles.center}>
        <title>Отписка от рассылок</title>
        <meta name="description" content="Фудграм - Отписка от рассылок" />
        <meta property="og:title" content="Отписка от рассылок" />
        {status === "loading" && (
          <h1 className={styles.title}>Отписываемся...</h1>
        )}
        {status === "success" && (
          <>
            <h1 className={styles.title}>
              Вы отписались от рассылок Foodgram
            </h1>
            <div className={styles.actions}>
              {authContext && profileHref !== undefined ? (
                <Button
                  href={profileHref}
                  modifier="style_dark"
                  className={styles.button}
                >
                  Настроить в профиле
                </Button>
              ) : (
                !authContext && (
                  <Button
                    href="/signin"
                    modifier="style_dark"
                    className={styles.button}
                  >
                    Войти
                  </Button>
                )
              )}
            </div>
          </>
        )}
        {status === "incomplete" && (
          <>
            <h1 className={styles.title}>Ссылка неполная</h1>
            <div className={styles.actions}>
              <Button
                href="/recipes"
                modifier="style_dark"
                className={styles.button}
              >
                К рецептам
              </Button>
            </div>
          </>
        )}
        {status === "error" && (
          <>
            <h1 className={styles.title}>Не получилось отписаться</h1>
            <p className={styles.message}>{errorMessage}</p>
          </>
        )}
      </Container>
    </Main>
  );
}

export default Unsubscribe;
