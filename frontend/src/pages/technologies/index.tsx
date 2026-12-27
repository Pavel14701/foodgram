import type { ReactElement } from "react";
import { Container } from "../../components/container";
import { Main } from "../../components/main";
import styles from "../info.module.scss";

const GITHUB_DOCS_URL = "https://github.com/Pavel14701/foodgram";

const CARDS: { title: string; text: string }[] = [
  {
    title: "Быстрые страницы",
    text: "Фото и видео хранятся в отдельном файловом хранилище, а картинки сжимаются автоматически. Страницы открываются быстрее и тратят меньше трафика.",
  },
  {
    title: "Письма не теряются",
    text: "Каждое письмо сначала сохраняется на сервере и уходит в очередь отправки. Если почтовый сервис недоступен, письмо дождётся своей очереди и будет доставлено позже.",
  },
  {
    title: "Сервер сверяется с описанием",
    text: "Ответы сервера автоматически сверяются с описанием его интерфейса. Расхождения находят проверки, а не пользователи сайта.",
  },
  {
    title: "Проверка файлов",
    text: "При загрузке файл проверяется на тип и размер. Слишком большой файл отклоняется сразу, а не после долгой отправки.",
  },
  {
    title: "Защита входа",
    text: "Число попыток входа, регистрации и сброса пароля ограничено. Подбор пароля перебором не работает.",
  },
  {
    title: "Защищённое соединение",
    text: "Сайт работает по HTTPS и передаёт браузеру заголовки безопасности, которые запрещают встраивание и подмену страниц.",
  },
];

export function Technologies(): ReactElement {
  return (
    <Main>
      <Container>
        <div className={styles.hero}>
          <h1 className={styles.heroTitle}>Технологии</h1>
          <p className={styles.heroText}>
            Что внутри сервиса и что это даёт в повседневном пользовании.
          </p>
        </div>

        <div className={styles.grid}>
          {CARDS.map((card) => (
            <div key={card.title} className={styles.card}>
              <h2 className={styles.cardTitle}>{card.title}</h2>
              <p className={styles.cardText}>{card.text}</p>
            </div>
          ))}
        </div>

        <p className={styles.docNote}>
          Подробно о технологиях:{" "}
          <a href={GITHUB_DOCS_URL} target="_blank" rel="noopener noreferrer">
            в документации проекта на GitHub
          </a>
        </p>
      </Container>
    </Main>
  );
}

export default Technologies;
