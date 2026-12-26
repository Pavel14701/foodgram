import type { ReactElement } from "react";
import { Container, Main } from "../../components";
import styles from "../info.module.scss";

const STACK: { area: string; chips: string[] }[] = [
  {
    area: "Backend",
    chips: [
      "Django",
      "Django REST",
      "PostgreSQL 16",
      "Redis 7",
      "Gunicorn",
      "S3/Garage",
    ],
  },
  {
    area: "Frontend",
    chips: ["React 19", "TypeScript", "Vite", "TanStack Query", "SCSS-модули"],
  },
  {
    area: "Данные",
    chips: ["PostgreSQL 16", "Redis 7", "Garage (S3)", "Docker volumes"],
  },
  {
    area: "CI/CD",
    chips: [
      "GitHub Actions",
      "Docker",
      "GHCR",
      "SSH deploy",
      "Telegram notify",
    ],
  },
];

export function Technologies(): ReactElement {
  return (
    <Main>
      <Container className={styles.info}>
        <div className={styles.hero}>
          <h1 className={styles.heroTitle}>Технологии</h1>
          <p className={styles.heroText}>Сервис на современном стеке</p>
        </div>

        <div className={`${styles.grid} ${styles.grid2}`}>
          {STACK.map((group) => (
            <div key={group.area} className={styles.card}>
              <h3 className={styles.cardTitle}>{group.area}</h3>
              <div className={styles.chips}>
                {group.chips.map((chip) => (
                  <span key={chip} className={styles.chip}>
                    {chip}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Container>
    </Main>
  );
}

export default Technologies;
