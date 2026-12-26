import { useContext, useState } from "react";
import type { ChangeEvent, ReactElement, SyntheticEvent } from "react";
import { Navigate } from "react-router";
import {
  Button,
  Container,
  ErrorText,
  Form,
  FormTitle,
  Input,
  Main,
} from "../../components";
import { AuthContext } from "../../contexts";
import styles from "../auth.module.scss";

export interface ResetPasswordProps {
  onPasswordReset: (email: string) => Promise<string | null>;
}

export function ResetPassword({
  onPasswordReset,
}: ResetPasswordProps): ReactElement {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const authContext = useContext(AuthContext);

  const onChange = (event: ChangeEvent<HTMLInputElement>): void => {
    setEmail(event.target.value);
  };

  return (
    <Main withBG asFlex>
      {authContext && <Navigate to="/recipes" replace />}
      <Container className={styles.center}>
        <title>Сброс пароля</title>
        <meta name="description" content="Фудграм - Сброс пароля" />
        <meta property="og:title" content="Сброс пароля" />
        <Form
          className={styles.form}
          onSubmit={(event: SyntheticEvent<HTMLFormElement>) => {
            event.preventDefault();
            void onPasswordReset(email).then((submitError) => {
              setError(submitError ?? "");
            });
          }}
        >
          <FormTitle>Сброс пароля</FormTitle>

          <Input
            required
            name="email"
            placeholder="Email"
            onChange={onChange}
            value={email}
          />
          {error !== "" && <ErrorText>{error}</ErrorText>}
          <Button
            modifier="style_dark"
            disabled={email === ""}
            type="submit"
            className={styles.button}
          >
            Сбросить
          </Button>
        </Form>
      </Container>
    </Main>
  );
}

export default ResetPassword;
