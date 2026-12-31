import { useContext, useEffect, useRef, useState } from "react";
import type { ReactElement } from "react";
import { useSearchParams } from "react-router";
import { api, authToken } from "../../api";
import type { components } from "../../api/generated/types";
import { Button, Container, ErrorText, Main } from "../../components";
import { getErrorMessage, isRateLimited } from "../../configs/errors";
import { AuthContext, UserContext } from "../../contexts";
import { patchMeProfile } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import styles from "../email-status.module.scss";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

export interface EmailConfirmProps {
  onProfileUpdate?: ((patch: Partial<UserPrivateOut>) => void) | undefined;
}

type ConfirmStatus = "loading" | "success" | "error";
type ResendState = "idle" | "sent" | "throttled";

export function EmailConfirm({
  onProfileUpdate,
}: EmailConfirmProps): ReactElement {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const authContext = useContext(AuthContext);
  const userContext = useContext(UserContext);
  const [status, setStatus] = useState<ConfirmStatus>(
    token === "" ? "error" : "loading",
  );
  const [resendState, setResendState] = useState<ResendState>("idle");
  const [resendError, setResendError] = useState("");
  // StrictMode дважды монтирует эффект: POST не дублируем.
  const requested = useRef(false);

  useEffect(() => {
    if (token === "" || requested.current) {
      return;
    }
    requested.current = true;
    api.auth
      .confirmEmail({ token })
      .then(() => {
        setStatus("success");
        // Сессия на момент ответа важнее контекста на момент монтирования:
        // бэк активирует аккаунт, кэш профиля должен это отразить.
        if (authToken.get() !== null) {
          patchMeProfile(queryClient, { email_confirmed: true });
          onProfileUpdate?.({ email_confirmed: true });
        }
      })
      .catch(() => {
        setStatus("error");
      });
  }, [token, onProfileUpdate]);

  const handleResend = (): void => {
    api.auth
      .resendEmailConfirm({ email: userContext.email ?? "" })
      .then(() => {
        setResendState("sent");
        setResendError("");
      })
      .catch((error: unknown) => {
        if (isRateLimited(error)) {
          setResendState("throttled");
          setResendError("");
        } else {
          setResendState("idle");
          setResendError(getErrorMessage(error));
        }
      });
  };

  const profileHref =
    userContext.id !== undefined
      ? `/user/${String(userContext.id)}`
      : undefined;

  return (
    <Main withBG asFlex>
      <Container className={styles.center}>
        <title>Подтверждение почты</title>
        <meta name="description" content="Фудграм - Подтверждение почты" />
        <meta property="og:title" content="Подтверждение почты" />
        {status === "loading" && (
          <h1 className={styles.title}>Подтверждаем почту...</h1>
        )}
        {status === "success" && (
          <>
            <h1 className={styles.title}>Почта подтверждена</h1>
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
            <h1 className={styles.title}>
              Ссылка недействительна или истекла
            </h1>
            {authContext ? (
              <>
                <div className={styles.actions}>
                  {userContext.email !== undefined && (
                    <Button
                      modifier="style_dark"
                      className={styles.button}
                      clickHandler={handleResend}
                    >
                      Отправить письмо ещё раз
                    </Button>
                  )}
                  {profileHref !== undefined && (
                    <Button
                      href={profileHref}
                      modifier="style_light"
                      className={styles.button}
                    >
                      В профиль
                    </Button>
                  )}
                </div>
                {resendState === "sent" && (
                  <p className={styles.note}>Письмо отправлено</p>
                )}
                {resendState === "throttled" && (
                  <p className={styles.note}>
                    Письмо уже отправлено, попробуйте через час
                  </p>
                )}
                {resendError !== "" && <ErrorText>{resendError}</ErrorText>}
              </>
            ) : (
              <>
                <div className={styles.actions}>
                  <Button
                    href="/signin"
                    modifier="style_dark"
                    className={styles.button}
                  >
                    Войти
                  </Button>
                </div>
                <p className={styles.note}>
                  Новое письмо можно запросить в профиле после входа.
                </p>
              </>
            )}
          </>
        )}
      </Container>
    </Main>
  );
}

export default EmailConfirm;
