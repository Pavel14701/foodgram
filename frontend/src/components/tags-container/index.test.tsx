import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TagsContainer } from "./index";

const tags = [
  { id: 6, name: "Выфвф", slug: "vyfvf" },
  { id: 1, name: "Обед", slug: "lunch" },
  { id: 3, name: "Ужин", slug: "dinner" },
  { id: 2, name: "Завтрак", slug: "breakfast" },
];

function getCounter(): HTMLElement {
  const counter = document.querySelector(".tagMore");
  if (!(counter instanceof HTMLElement)) {
    throw new Error("не найден счётчик «+N»");
  }
  return counter;
}

describe("TagsContainer: лимит тегов на карточке", () => {
  it("без лимита показываются все теги (страница рецепта, превью)", () => {
    const { container } = render(<TagsContainer tags={tags} />);
    expect(container.textContent).toBe("ВыфвфОбедУжинЗавтрак");
    expect(container.querySelector(".tagMore")).toBeNull();
  });

  it("лимит 3 при 3 тегах: все видны в порядке API, счётчика нет", () => {
    const three = tags.slice(0, 3);
    const { container } = render(<TagsContainer tags={three} limit={3} />);
    expect(container.textContent).toBe("ВыфвфОбедУжин");
    expect(container.querySelector(".tagMore")).toBeNull();
  });

  it("5 тегов при лимите 3: 3 пилюли и «+2», подпись перечисляет скрытые", () => {
    const five = [
      { id: 6, name: "Выфвф", slug: "vyfvf" },
      { id: 1, name: "Обед", slug: "lunch" },
      { id: 3, name: "Ужин", slug: "dinner" },
      { id: 2, name: "Завтрак", slug: "breakfast" },
      { id: 4, name: "Десерт", slug: "dessert" },
    ];
    const { container } = render(<TagsContainer tags={five} limit={3} />);
    const counter = getCounter();
    expect(counter.textContent).toBe("+2");
    // порядок сида: завтрак, обед, ужин видны; скрылись десерт и выфвф
    expect(container.textContent).toBe("ЗавтракОбедУжин+2");
    expect(counter).toHaveAttribute("title", "Ещё теги: Десерт, Выфвф");
    expect(counter).toHaveAttribute("aria-label", "Ещё теги: Десерт, Выфвф");
  });

  it("дефолтные теги ТЗ идут первыми в порядке сида, остальные: как в API", () => {
    const { container } = render(<TagsContainer tags={tags} limit={2} />);
    expect(container.textContent).toBe("ЗавтракОбед+2");
    expect(getCounter()).toHaveAttribute("title", "Ещё теги: Ужин, Выфвф");
  });

  it("тег без slug: не-дефолтный (после дефолтных, в порядке API)", () => {
    const slugless = [
      { id: 7, name: "Ааа" },
      { id: 2, name: "Завтрак", slug: "breakfast" },
      { id: 8, name: "Ббб" },
    ];
    const { container } = render(<TagsContainer tags={slugless} limit={2} />);
    expect(container.textContent).toBe("ЗавтракАаа+1");
    expect(getCounter()).toHaveAttribute("title", "Ещё теги: Ббб");
  });

  it("tags отсутствуют: рендерится null (как раньше)", () => {
    const { container } = render(<TagsContainer tags={undefined} limit={3} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("счётчик не кликабелен (карточка целиком ведёт на рецепт)", () => {
    const five = [
      ...tags,
      { id: 4, name: "Десерт", slug: "dessert" },
      { id: 5, name: "Напиток", slug: "drink" },
    ];
    render(<TagsContainer tags={five} limit={3} />);
    expect(getCounter().tagName).toBe("DIV");
    expect(screen.queryByRole("button")).toBeNull();
  });
});
