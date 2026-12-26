import type { ReactElement } from "react";
import { useNavigate } from "react-router";
import { Button, Container, Main } from "../../components";
import image from "../../images/not-found.png";
import styles from "../pages.module.scss";

export function NotFound(): ReactElement {
  const navigate = useNavigate();
  const handleClick = (): void => {
    void navigate("/recipes", { replace: true });
  };

  return (
    <Main className={styles.root}>
      <Container>
        <img src={image} alt="логотип." />
        <p className={styles.text}>Страница не найдена</p>
        <Button
          modifier="style_dark"
          className={styles.button}
          clickHandler={handleClick}
        >
          На главную
        </Button>
      </Container>
    </Main>
  );
}

export default NotFound;
