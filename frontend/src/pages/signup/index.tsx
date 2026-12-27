import { useContext, useState } from "react";
import type { ChangeEvent, ReactElement, SyntheticEvent } from "react";
import { Navigate } from "react-router";
import {
  Button,
  Container,
  Form,
  FormTitle,
  Input,
  Main,
} from "../../components";
import { AuthContext } from "../../contexts";
import type { SubmitErrorState } from "../../configs/errors";
import styles from "../auth.module.scss";

export interface SignUpProps {
  onSignUp: (input: {
    email: string;
    password: string;
    username: string;
    first_name: string;
    last_name: string;
  }) => void;
  submitError: SubmitErrorState;
  setSubmitError: (state: SubmitErrorState) => void;
  successNotice?: string | undefined;
}

interface SignUpValues {
  first_name: string;
  last_name: string;
  username: string;
  email: string;
  password: string;
}

export function SignUp({
  onSignUp,
  submitError,
  setSubmitError,
  successNotice,
}: SignUpProps): ReactElement {
  const [values, setValues] = useState<SignUpValues>({
    first_name: "",
    last_name: "",
    username: "",
    email: "",
    password: "",
  });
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
        <title>Регистрация</title>
        <meta name="description" content="Фудграм - Регистрация" />
        <meta property="og:title" content="Регистрация" />
        <Form
          className={styles.form}
          onSubmit={(event: SyntheticEvent<HTMLFormElement>) => {
            event.preventDefault();
            onSignUp(values);
          }}
        >
          <FormTitle>Регистрация</FormTitle>
          <Input
            placeholder="Имя"
            name="first_name"
            required
            isAuth={true}
            onChange={onChange}
          />
          <Input
            placeholder="Фамилия"
            name="last_name"
            required
            isAuth={true}
            onChange={onChange}
          />
          <Input
            placeholder="Имя пользователя"
            name="username"
            required
            isAuth={true}
            onChange={onChange}
          />

          <Input
            placeholder="Адрес электронной почты"
            name="email"
            required
            isAuth={true}
            onChange={onChange}
          />
          <Input
            placeholder="Пароль"
            type="password"
            name="password"
            required
            isAuth={true}
            submitError={submitError}
            onChange={onChange}
          />
          <Button
            modifier="style_dark"
            type="submit"
            className={styles.button}
          >
            Создать аккаунт
          </Button>
          {successNotice !== undefined && successNotice !== "" && (
            <p className={styles.successNote} role="status">
              {successNotice}
            </p>
          )}
        </Form>
      </Container>
    </Main>
  );
}

export default SignUp;
