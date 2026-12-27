import { useContext, useState } from "react";
import type { ReactElement } from "react";
import cn from "classnames";
import { api } from "../../api";
import type { components } from "../../api/generated/types";
import { Button } from "../button";
import { Checkbox } from "../checkbox";
import { ErrorText } from "../error-text";
import { getErrorMessage, isRateLimited } from "../../configs/errors";
import { UserContext } from "../../contexts";
import { patchMeProfile } from "../../di/query-cache";
import { queryClient } from "../../di/QueryProvider";
import styles from "./email-settings.module.scss";

type UserPrivateOut = components["schemas"]["UserPrivateOut"];

const MAILINGS_LABEL = "Рассылки о новых рецептах";

export interface EmailSettingsProps {
  onProfileUpdate?: ((patch: Partial<UserPrivateOut>) => void) | undefined;
}

type ResendState = "idle" | "sent" | "throttled";

/** Компактный блок "Почта" в личном кабинете (свой профиль /user/:id). */
export function EmailSettings({
  onProfileUpdate,
}: EmailSettingsProps): ReactElement {
  const userContext = useContext(UserContext);
  const [mailoutsOverride, setMailoutsOverride] = useState<boolean | null>(
    null,
  );
  const [resendState, setResendState] = useState<ResendState>("idle");
  const [resendError, setResendError] = useState("");
  const [toggleError, setToggleError] = useState("");
  const [togglePending, setTogglePending] = useState(false);

  const email = userContext.email;
  const emailConfirmed = userContext.email_confirmed ?? false;
  const mailoutsEnabled =
    mailoutsOverride ?? userContext.mailouts_enabled ?? false;
  const resendBlocked = resendState === "throttled";
  const toggleLocked = !emailConfirmed && !mailoutsEnabled;

  const handleResend = (): void => {
    api.auth
      .resendEmailConfirm({ email: email ?? "" })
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

  const handleMailoutsToggle = (): void => {
    if (togglePending || toggleLocked) {
      return;
    }
    setTogglePending(true);
    api.users
      .updateMe({ mailouts_enabled: !mailoutsEnabled })
      .then((updated) => {
        setMailoutsOverride(updated.mailouts_enabled);
        patchMeProfile(queryClient, updated);
        onProfileUpdate?.(updated);
        setToggleError("");
      })
      .catch((error: unknown) => {
        setToggleError(getErrorMessage(error));
      })
      .finally(() => {
        setTogglePending(false);
      });
  };

  return (
    <div className={styles.block}>
      <p className={styles.status}>
        {emailConfirmed ? "Почта подтверждена" : "Почта не подтверждена"}
      </p>
      {!emailConfirmed && email !== undefined && (
        <>
          {!resendBlocked && (
            <Button
              modifier="style_light"
              className={styles.resendButton}
              clickHandler={handleResend}
            >
              Отправить письмо ещё раз
            </Button>
          )}
          {resendState === "sent" && (
            <p className={styles.note}>Письмо отправлено</p>
          )}
          {resendBlocked && (
            <p className={styles.note}>
              Письмо уже отправлено, попробуйте через час
            </p>
          )}
          {resendError !== "" && <ErrorText>{resendError}</ErrorText>}
        </>
      )}
      <div className={styles.mailouts}>
        <Checkbox
          id="mailouts"
          name={MAILINGS_LABEL}
          value={mailoutsEnabled}
          onChange={toggleLocked ? undefined : handleMailoutsToggle}
          className={cn({ [styles.pillDisabled]: toggleLocked })}
        />
        {toggleLocked && (
          <p className={styles.hint}>
            Подтвердите почту, чтобы получать рассылки
          </p>
        )}
      </div>
      {toggleError !== "" && <ErrorText>{toggleError}</ErrorText>}
    </div>
  );
}

export default EmailSettings;
