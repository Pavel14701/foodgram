import { useState } from "react";
import type { ReactElement, SyntheticEvent } from "react";
import {
  Button,
  Container,
  ErrorText,
  FileInput,
  Form,
  FormTitle,
  Main,
} from "../../components";
import styles from "../auth.module.scss";

export interface UpdateAvatarProps {
  onAvatarChange: (file: File) => Promise<string | null>;
  loggedIn?: boolean | null | undefined;
}

export function UpdateAvatar({
  onAvatarChange,
}: UpdateAvatarProps): ReactElement {
  const [avatarFile, setAvatarFile] = useState<File | null>(null);
  const [updated, setUpdated] = useState(false);
  const [error, setError] = useState("");

  const checkIfDisabled = (): boolean => {
    return avatarFile === null || !updated;
  };

  return (
    <Main withBG asFlex>
      <Container className={styles.center}>
        <title>Редактирование аватара</title>
        <meta name="description" content="Фудграм - Редактирование аватара" />
        <meta property="og:title" content="Редактирование аватара" />
        <Form
          className={styles.form}
          onSubmit={(event: SyntheticEvent<HTMLFormElement>) => {
            event.preventDefault();
            if (checkIfDisabled() || avatarFile === null) {
              setError("Аватар не выбран или не заменен");
              return;
            }
            void onAvatarChange(avatarFile).then((submitError) => {
              setError(submitError ?? "");
            });
          }}
        >
          <FormTitle>Аватар</FormTitle>
          <FileInput
            onChange={(file) => {
              setUpdated(true);
              setError("");
              setAvatarFile(file);
            }}
            fileTypes={["image/png", "image/jpeg"]}
            fileSize={5000}
            className={styles.fileInput}
            file={avatarFile}
          />
          {error !== "" && <ErrorText>{error}</ErrorText>}
          <Button
            modifier="style_dark"
            type="submit"
            className={styles.button}
          >
            Обновить аватар
          </Button>
        </Form>
      </Container>
    </Main>
  );
}

export default UpdateAvatar;
