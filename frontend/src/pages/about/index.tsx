import type { ReactElement } from "react";
import { Button } from "../../components/button";
import { Container } from "../../components/container";
import { Main } from "../../components/main";
import styles from "../info.module.scss";

const CARDS: { title: string; text: string }[] = [
  {
    title: "Рецепты",
    text: "Рецепт собирается из блоков: текст с форматированием, фото, видеофайл или ссылка на видео, галерея. Галерея показывается рядом, лентой, каруселью или коллажем.",
  },
  {
    title: "Предпросмотр и правка",
    text: "Предпросмотр выглядит точно как опубликованная страница. Уже опубликованный рецепт можно продолжать править.",
  },
  {
    title: "Каталог",
    text: "Пять тегов, фильтр по ним, постраничная навигация и отбор по автору, избранным и списку покупок. В справочнике около 2200 ингредиентов с единицами измерения.",
  },
  {
    title: "Избранное и список покупок",
    text: "Любимые рецепты собираются в отдельном разделе. В списке покупок одинаковые ингредиенты суммируются, список выгружается в PDF: листы списка и листы рецептов со ссылкой и QR-кодом.",
  },
  {
    title: "Подписки",
    text: "Подписывайтесь на авторов: их новые рецепты появляются в ленте «Мои подписки».",
  },
  {
    title: "Аккаунт и почта",
    text: "Регистрация и вход по email, у профиля есть аватар; подтверждение почты и восстановление пароля по ссылке из письма. Подписчики получают письма о новых рецептах и еженедельный дайджест, отписка в один клик.",
  },
];

export function About(): ReactElement {
  return (
    <Main>
      <Container>
        <div className={styles.hero}>
          <h1 className={styles.heroTitle}>Foodgram</h1>
          <p className={styles.heroText}>
            Сервис рецептов: записывайте рецепты пошаговыми блоками, сохраняйте
            избранное, собирайте список покупок и следите за авторами. Фото и
            видео загружаются с лимитами по типу и размеру, картинки сжимаются
            на сервере, поэтому страницы открываются быстрее.
          </p>
        </div>

        <div className={styles.heroActions}>
          <Button
            href="/recipes"
            modifier="style_dark"
            className={styles.heroButton}
          >
            Открыть каталог
          </Button>
        </div>

        <div className={styles.grid}>
          {CARDS.map((card) => (
            <div key={card.title} className={styles.card}>
              <h2 className={styles.cardTitle}>{card.title}</h2>
              <p className={styles.cardText}>{card.text}</p>
            </div>
          ))}
        </div>
      </Container>
    </Main>
  );
}

export default About;
