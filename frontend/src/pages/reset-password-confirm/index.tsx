import { useRef, useState } from "react";
import type { ChangeEvent, ReactElement, SyntheticEvent } from "react";
import { useSearchParams } from "react-router";
import { api, authToken, ApiError } from "../../api";
import { Button, Container, ErrorText, Input, Main } from "../../components";
import { getErrorMessage } from "../../configs/errors";
import styles from "../email-status.module.scss";

export interface ResetPasswordConfirmProps {
  onSessionRevoked?: (() => void) | undefined;
}

type PageStatus = "form" | "success" | "error";

interface NewPasswordValues {
  new_password: string;
  repeat_password: string;
}

export function ResetPasswordConfirm({
  onSessionRevoked,
}: ResetPasswordConfirmProps): ReactElement {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [status, setStatus] = useState<PageStatus>(
    token === "" ? "error" : "form",
  );
  const [values, setValues] = useState<NewPasswordValues>({
    new_password: "",
    repeat_password: "",
  });
  const [submitError, setSubmitError] = useState("");
  const submitted = useRef(false);

  const onChange = (event: ChangeEvent<HTMLInputElement>): void => {
    setSubmitError("");
    const { name, value: nextValue } = event.target;
    setValues((prevValues) => ({ ...prevValues, [name]: nextValue }));
  };

  const handleSubmit = (event: SyntheticEvent<HTMLFormElement>): void => {
    event.preventDefault();
    if (values.new_password.length < 8) {
      setSubmitError("Пароль должен содержать минимум 8 символов");
      return;
    }
    if (values.new_password !== values.repeat_password) {
      setSubmitError("Пароли не совпадают");
      return;
    }
    if (submitted.current) {
      return;
    }
    submitted.current = true;
    api.auth
      .resetPasswordConfirm({
        token,
        new_password: values.new_password,
      })
      .then(() => {
        setStatus("success");
        // Бэк отозвал все сессии пользователя: локальный токен больше
        // не действует, выполняем штатный выход (штатный logout-запрос
        // вернул бы ошибку: токен уже недействителен).
        if (authToken.get() !== null) {
          onSessionRevoked?.();
        }
      })
      .catch((error: unknown) => {
        submitted.current = false;
        if (error instanceof ApiError && "token" in error.fieldErrors()) {
          setStatus("error");
          setSubmitError("");
          return;
        }
        setSubmitError(getErrorMessage(error));
      });
  };

  return (
    <Main withBG asFlex>
      <Container className={styles.center}>
        <title>Новый пароль</title>
        <meta name="description" content="Фудграм - Новый пароль" />
        <meta property="og:title" content="Новый пароль" />
        {status === "form" && (
          <>
            <h1 className={styles.title}>Новый пароль</h1>
            <form className={styles.form} onSubmit={handleSubmit}>
              <Input
                required
                isAuth={true}
                type="password"
                name="new_password"
                placeholder="Новый пароль"
                maxLength={128}
                onChange={onChange}
              />
              <Input
                required
                isAuth={true}
                type="password"
                name="repeat_password"
                placeholder="Повторите пароль"
                maxLength={128}
                onChange={onChange}
              />
              {submitError !== "" && <ErrorText>{submitError}</ErrorText>}
              <div className={styles.actions}>
                <Button modifier="style_dark" type="submit">
                  Сохранить
                </Button>
              </div>
            </form>
          </>
        )}
        {status === "success" && (
          <>
            <h1 className={styles.title}>Пароль изменён</h1>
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
        )}
        {status === "error" && (
          <>
            <h1 className={styles.title}>
              Ссылка недействительна или истекла
            </h1>
            <div className={styles.actions}>
              <Button
                href="/forgot-password"
                modifier="style_dark"
                className={styles.button}
              >
                Запросить новую
              </Button>
            </div>
          </>
        )}
      </Container>
    </Main>
  );
}

export default ResetPasswordConfirm;
