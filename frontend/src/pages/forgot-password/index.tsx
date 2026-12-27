import { useState } from "react";
import type { ChangeEvent, ReactElement, SyntheticEvent } from "react";
import { api } from "../../api";
import { Button, Container, ErrorText, Input, Main } from "../../components";
import { getErrorMessage, isRateLimited } from "../../configs/errors";
import styles from "../email-status.module.scss";

export function ForgotPassword(): ReactElement {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [submitError, setSubmitError] = useState("");

  const onChange = (event: ChangeEvent<HTMLInputElement>): void => {
    setSubmitError("");
    setEmail(event.target.value);
  };

  const handleSubmit = (event: SyntheticEvent<HTMLFormElement>): void => {
    event.preventDefault();
    // Ответ всегда 204 при валидном email: существование учётки не
    // раскрывается, поэтому текст успеха один для любого email.
    api.auth
      .resetPassword({ email })
      .then(() => {
        setSent(true);
        setSubmitError("");
      })
      .catch((error: unknown) => {
        if (isRateLimited(error)) {
          setSubmitError("Слишком много попыток. Попробуйте через час.");
        } else {
          setSubmitError(getErrorMessage(error));
        }
      });
  };

  return (
    <Main withBG asFlex>
      <Container className={styles.center}>
        <title>Восстановление пароля</title>
        <meta name="description" content="Фудграм - Восстановление пароля" />
        <meta property="og:title" content="Восстановление пароля" />
        <h1 className={styles.title}>Восстановление пароля</h1>
        {sent ? (
          <>
            <p className={styles.message}>
              Если аккаунт с такой почтой существует, мы отправили письмо со
              ссылкой. Ссылка действует 60 минут.
            </p>
            <div className={styles.actions}>
              <Button
                href="/signin"
                modifier="style_dark"
                className={styles.button}
              >
                Войти
              </Button>
            </div>
          </>
        ) : (
          <form className={styles.form} onSubmit={handleSubmit}>
            <Input
              required
              type="email"
              name="email"
              placeholder="Email"
              onChange={onChange}
              value={email}
            />
            {submitError !== "" && <ErrorText>{submitError}</ErrorText>}
            <div className={styles.actions}>
              <Button
                modifier="style_dark"
                type="submit"
                disabled={email === ""}
              >
                Восстановить
              </Button>
            </div>
          </form>
        )}
      </Container>
    </Main>
  );
}

export default ForgotPassword;
