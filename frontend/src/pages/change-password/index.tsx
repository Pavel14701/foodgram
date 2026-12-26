import { useState } from "react";
import type { ChangeEvent, ReactElement, SyntheticEvent } from "react";
import {
  Button,
  ChangePasswordText,
  Container,
  Form,
  FormTitle,
  Input,
  Main,
} from "../../components";
import type { SubmitErrorState } from "../../configs/errors";
import styles from "../pages.module.scss";
import formStyles from "../auth.module.scss";

export interface ChangePasswordProps {
  onPasswordChange: (input: {
    current_password: string;
    new_password: string;
  }) => void;
  submitError: SubmitErrorState;
  setSubmitError: (state: SubmitErrorState) => void;
  loggedIn?: boolean | null | undefined;
}

interface ChangePasswordValues {
  current_password: string;
  new_password: string;
  repeat_password: string;
}

export function ChangePassword({
  onPasswordChange,
  submitError,
  setSubmitError,
}: ChangePasswordProps): ReactElement {
  const [values, setValues] = useState<ChangePasswordValues>({
    current_password: "",
    new_password: "",
    repeat_password: "",
  });

  const onChange = (event: ChangeEvent<HTMLInputElement>): void => {
    setSubmitError({ submitError: "" });
    const { name, value: nextValue } = event.target;
    setValues((prevValues) => ({ ...prevValues, [name]: nextValue }));
  };

  return (
    <Main withBG asFlex>
      <Container className={formStyles.center}>
        <title>Изменить пароль</title>
        <meta name="description" content="Фудграм - Изменить пароль" />
        <meta property="og:title" content="Изменить пароль" />
        <Form
          className={formStyles.form}
          onSubmit={(event: SyntheticEvent<HTMLFormElement>) => {
            event.preventDefault();
            onPasswordChange({
              current_password: values.current_password,
              new_password: values.new_password,
            });
          }}
        >
          <FormTitle>Изменить пароль</FormTitle>
          <Input
            required
            isAuth={true}
            placeholder="Старый пароль"
            type="password"
            name="current_password"
            onChange={onChange}
          />
          <Input
            required
            isAuth={true}
            placeholder="Новый пароль"
            type="password"
            name="new_password"
            onChange={onChange}
          />
          <ul className={styles.texts}>
            <li className={styles.text}>
              <ChangePasswordText text="Ваш пароль не должен совпадать с вашим именем или другой персональной информацией или быть слишком похожим на неё" />
            </li>
            <li className={styles.text}>
              <ChangePasswordText text="Ваш пароль должен содержать как минимум 8 символов" />
            </li>
            <li className={styles.text}>
              <ChangePasswordText text="Ваш пароль не может быть одним из широко распространённых паролей" />
            </li>
            <li className={styles.text}>
              <ChangePasswordText text="Ваш пароль не может состоять только из цифр" />
            </li>
          </ul>
          <Input
            required
            isAuth={true}
            placeholder="Подтвердите новый пароль"
            type="password"
            name="repeat_password"
            submitError={submitError}
            onChange={onChange}
          />
          <Button
            modifier="style_dark"
            type="submit"
            className={formStyles.button}
            disabled={values.new_password !== values.repeat_password}
          >
            Изменить пароль
          </Button>
        </Form>
      </Container>
    </Main>
  );
}

export default ChangePassword;
