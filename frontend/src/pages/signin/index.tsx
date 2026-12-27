import { useContext, useState } from "react";
import type { ChangeEvent, ReactElement, SyntheticEvent } from "react";
import { Navigate } from "react-router";
import {
  Button,
  Container,
  Form,
  FormTitle,
  Input,
  LinkComponent,
  Main,
} from "../../components";
import { AuthContext } from "../../contexts";
import type { SubmitErrorState } from "../../configs/errors";
import styles from "../auth.module.scss";

export interface SignInProps {
  onSignIn: (input: { email: string; password: string }) => void;
  submitError: SubmitErrorState;
  setSubmitError: (state: SubmitErrorState) => void;
}

export function SignIn({
  onSignIn,
  submitError,
  setSubmitError,
}: SignInProps): ReactElement {
  const [values, setValues] = useState({ email: "", password: "" });
  const authContext = useContext(AuthContext);

  const onChange = (event: ChangeEvent<HTMLInputElement>): void => {
    setSubmitError({ submitError: "" });
    const { name, value: nextValue } = event.target;
    setValues((prevValues) => ({ ...prevValues, [name]: nextValue }));
  };

  return (
    <Main withBG asFlex>
      {authContext && <Navigate to="/recipes" replace />}
      <Container className={styles.center}>
        <title>Войти на сайт</title>
        <meta name="description" content="Фудграм - Войти на сайт" />
        <meta property="og:title" content="Войти на сайт" />
        <Form
          className={styles.form}
          onSubmit={(event: SyntheticEvent<HTMLFormElement>) => {
            event.preventDefault();
            onSignIn(values);
          }}
        >
          <FormTitle>Войти</FormTitle>

          <Input
            required
            isAuth={true}
            name="email"
            placeholder="Email"
            onChange={onChange}
          />
          <Input
            required
            isAuth={true}
            type="password"
            name="password"
            placeholder="Пароль"
            submitError={submitError}
            onChange={onChange}
          />
          <LinkComponent
            href="/forgot-password"
            className={styles.forgotLink}
            title="Забыли пароль?"
          />
          <Button
            modifier="style_dark"
            type="submit"
            className={styles.button}
          >
            Войти
          </Button>
        </Form>
      </Container>
    </Main>
  );
}

export default SignIn;
