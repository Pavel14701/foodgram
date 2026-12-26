import type { ReactElement } from "react";
import { Container, Main } from "../../components";
import styles from "../info.module.scss";

const FEATURES: { title: string; text: string }[] = [
  {
    title: "Рецепты",
    text: "Публикация рецептов с фото и ингредиентами",
  },
  {
    title: "Подписки",
    text: "Лента рецептов любимых авторов",
  },
  {
    title: "Избранное",
    text: "Любимые рецепты в отдельном разделе",
  },
  {
    title: "Список покупок",
    text: "Ингредиенты с суммированием и выгрузкой в PDF",
  },
  {
    title: "Фильтры",
    text: "Отбор рецептов по тегам",
  },
  {
    title: "Профиль",
    text: "Аватар и настройки аккаунта",
  },
];

export function About(): ReactElement {
  return (
    <Main>
      <Container className={styles.info}>
        <div className={styles.hero}>
          <h1 className={styles.heroTitle}>Foodgram</h1>
          <p className={styles.heroText}>
            Продуктовый помощник: рецепты, подписки, список покупок
          </p>
        </div>

        <div className={styles.grid}>
          {FEATURES.map((feature) => (
            <div key={feature.title} className={styles.card}>
              <h3 className={styles.cardTitle}>{feature.title}</h3>
              <p className={styles.cardText}>{feature.text}</p>
            </div>
          ))}
        </div>
      </Container>
    </Main>
  );
}

export default About;
