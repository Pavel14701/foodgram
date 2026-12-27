import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { Technologies } from "./index";

function renderTechnologies(): void {
  render(
    <MemoryRouter initialEntries={["/technologies"]}>
      <Technologies />
    </MemoryRouter>,
  );
}

describe("Technologies", () => {
  it("у страницы ровно один h1 с названием «Технологии»", () => {
    renderTechnologies();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(
      screen.getByRole("heading", { level: 1, name: "Технологии" }),
    ).toBeInTheDocument();
  });

  it("ровно шесть карточек с заголовками второго уровня", () => {
    renderTechnologies();
    const titles = [
      "Быстрые страницы",
      "Письма не теряются",
      "Сервер сверяется с описанием",
      "Проверка файлов",
      "Защита входа",
      "Защищённое соединение",
    ];
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(6);
    for (const title of titles) {
      expect(
        screen.getByRole("heading", { level: 2, name: title }),
      ).toBeInTheDocument();
    }
  });

  it("внешняя ссылка на документацию: href, target и rel", () => {
    renderTechnologies();
    const link = screen.getByRole("link", {
      name: "в документации проекта на GitHub",
    });
    expect(link).toHaveAttribute(
      "href",
      "https://github.com/Pavel14701/foodgram",
    );
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("в тексте страницы нет названий библиотек и технологий", () => {
    renderTechnologies();
    const text = document.body.textContent;
    expect(text).not.toMatch(
      /React|Django|Celery|Redis|OpenAPI|PostgreSQL|TypeScript/i,
    );
  });
});
