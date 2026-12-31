import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { Pagination } from "./index";

/** Считывает окно пагинации из DOM: номера и "dots" в порядке следования. */
function readWindow(container: HTMLElement): (number | "dots")[] {
  const cells: (number | "dots")[] = [];
  for (const cell of container.querySelectorAll(".paginationItem")) {
    if (cell.classList.contains("paginationDots")) {
      cells.push("dots");
    } else {
      cells.push(Number(cell.textContent));
    }
  }
  return cells;
}

/** Рендерит пагинацию на total страницах с активной active и читает окно. */
function renderWindow(total: number, active: number): (number | "dots")[] {
  const { container, unmount } = render(
    <Pagination
      count={total * 6}
      limit={6}
      page={active}
      onPageChange={() => undefined}
    />,
  );
  const windowCells = readWindow(container);
  unmount();
  return windowCells;
}

/** Стрелка-кнопка пагинации по стороне (в тестах классы SCSS не хэшируются). */
function getArrow(
  container: HTMLElement,
  side: "arrowLeft" | "arrowRight",
): HTMLElement {
  const found = container.querySelector(`.${side}`);
  if (!(found instanceof HTMLElement)) {
    throw new Error(`не найдена стрелка ${side}`);
  }
  return found;
}

interface WindowCase {
  total: number;
  active: number;
  expected: (number | "dots")[];
}

/** Вынимает текстовые узлы SSR-разметки: номера страниц и "...". */
function parseWindowCells(markup: string): (number | "dots")[] {
  const rawTexts = markup.match(/>([^<>]*)</g) ?? [];
  const cells: (number | "dots")[] = [];
  for (const raw of rawTexts) {
    const text = raw.slice(1, -1);
    if (text === "...") {
      cells.push("dots");
    } else if (text !== "") {
      cells.push(Number(text));
    }
  }
  return cells;
}

describe("Pagination", () => {
  it("одна страница: компонент не рендерится", () => {
    const { container } = render(
      <Pagination
        count={6}
        limit={6}
        page={1}
        onPageChange={() => undefined}
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("ноль рецептов: компонент не рендерится", () => {
    const { container } = render(
      <Pagination
        count={0}
        limit={6}
        page={1}
        onPageChange={() => undefined}
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("рендерит нужное количество страниц", () => {
    render(
      <Pagination
        count={18}
        limit={6}
        page={2}
        onPageChange={() => undefined}
      />,
    );
    expect(screen.getByText("1")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
  });

  it("клик по странице вызывает onPageChange", async () => {
    const onPageChange = vi.fn();
    render(
      <Pagination count={18} limit={6} page={1} onPageChange={onPageChange} />,
    );
    await userEvent.click(screen.getByText("3"));
    expect(onPageChange).toHaveBeenCalledWith(3);
  });

  it("страницы: настоящие кнопки: aria-label, aria-current, type=button", () => {
    render(
      <Pagination
        count={18}
        limit={6}
        page={2}
        onPageChange={() => undefined}
      />,
    );
    const two = screen.getByRole("button", { name: "Страница 2" });
    expect(two).toHaveAttribute("type", "button");
    expect(two).toHaveAttribute("aria-current", "page");
    const one = screen.getByRole("button", { name: "Страница 1" });
    expect(one).not.toHaveAttribute("aria-current");
    expect(one).toBeEnabled();
  });

  it("стрелки: кнопки с aria-label; на краях disabled", async () => {
    const onPageChange = vi.fn();
    const { container } = render(
      <Pagination count={18} limit={6} page={1} onPageChange={onPageChange} />,
    );
    const arrowLeft = getArrow(container, "arrowLeft");
    const arrowRight = getArrow(container, "arrowRight");
    expect(arrowLeft.tagName).toBe("BUTTON");
    expect(arrowRight.tagName).toBe("BUTTON");
    expect(arrowLeft).toBeDisabled();
    expect(arrowLeft).toHaveAttribute("aria-label", "Предыдущая страница");
    expect(arrowLeft).toHaveClass("arrowDisabled");
    expect(arrowRight).toBeEnabled();
    expect(arrowRight).toHaveAttribute("aria-label", "Следующая страница");
    expect(arrowRight).not.toHaveClass("arrowDisabled");
    await userEvent.click(arrowRight);
    expect(onPageChange).toHaveBeenCalledWith(2);
    expect(onPageChange).toHaveBeenCalledTimes(1);
  });

  it("на последней странице стрелка вперёд disabled, назад работает", async () => {
    const onPageChange = vi.fn();
    const { container } = render(
      <Pagination count={18} limit={6} page={3} onPageChange={onPageChange} />,
    );
    const arrowLeft = getArrow(container, "arrowLeft");
    const arrowRight = getArrow(container, "arrowRight");
    expect(arrowRight).toBeDisabled();
    expect(arrowRight).toHaveClass("arrowDisabled");
    expect(arrowLeft).toBeEnabled();
    expect(arrowLeft).not.toHaveClass("arrowDisabled");
    await userEvent.click(arrowLeft);
    expect(onPageChange).toHaveBeenCalledWith(2);
    expect(onPageChange).toHaveBeenCalledTimes(1);
  });

  it("при сотнях страниц рендерит окно с краями и многоточиями", () => {
    // 120 страниц, активна 50: 1 ... 49 50 51 ... 120
    render(
      <Pagination
        count={720}
        limit={6}
        page={50}
        onPageChange={() => undefined}
      />,
    );
    expect(screen.getByText("1")).toBeInTheDocument();
    expect(screen.getByText("49")).toBeInTheDocument();
    expect(screen.getByText("50")).toBeInTheDocument();
    expect(screen.getByText("51")).toBeInTheDocument();
    expect(screen.getByText("120")).toBeInTheDocument();
    // по многоточию с обеих сторон окна
    expect(screen.getAllByText("...")).toHaveLength(2);
    // далёкие страницы в DOM не попадают
    expect(screen.queryByText("2")).not.toBeInTheDocument();
    expect(screen.queryByText("100")).not.toBeInTheDocument();
    // всего номеров: 5, не 120
    expect(screen.getAllByText(/^[0-9]+$/)).toHaveLength(5);
  });

  it("у начала окна соседние страницы без многоточия после первой", () => {
    render(
      <Pagination
        count={720}
        limit={6}
        page={1}
        onPageChange={() => undefined}
      />,
    );
    expect(screen.getByText("1")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("...")).toBeInTheDocument();
    // сразу после первой страницы многоточия нет
    const numbers = screen
      .getAllByText(/^[0-9]+$/)
      .map((el) => el.textContent);
    expect(numbers).toEqual(["1", "2", "3", "4", "120"]);
  });

  it("клик по последней странице в окне вызывает onPageChange", async () => {
    const onPageChange = vi.fn();
    render(
      <Pagination
        count={720}
        limit={6}
        page={50}
        onPageChange={onPageChange}
      />,
    );
    await userEvent.click(screen.getByText("120"));
    expect(onPageChange).toHaveBeenCalledWith(120);
  });

  it("на 100 страницах не рендерится 100 кнопок", () => {
    // кейс из претензии: count=600, limit=6 -> 100 страниц,
    // но в DOM попадают только края и соседи активной
    render(
      <Pagination
        count={600}
        limit={6}
        page={1}
        onPageChange={() => undefined}
      />,
    );
    const numbers = screen.getAllByText(/^[0-9]+$/);
    expect(numbers).toHaveLength(5);
    expect(numbers.map((element) => element.textContent)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "100",
    ]);
    expect(screen.getByText("...")).toBeInTheDocument();
  });

  it("ровно 8 страниц: уже окно с многоточием", () => {
    // граница: 8 > 5 -> оконный режим
    render(
      <Pagination
        count={48}
        limit={6}
        page={1}
        onPageChange={() => undefined}
      />,
    );
    const numbers = screen.getAllByText(/^[0-9]+$/);
    expect(numbers).toHaveLength(5);
    expect(numbers.map((element) => element.textContent)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "8",
    ]);
    expect(screen.getByText("...")).toBeInTheDocument();
    expect(screen.queryByText("5")).not.toBeInTheDocument();
    expect(screen.queryByText("7")).not.toBeInTheDocument();
  });

  it("ровно 6 страниц: видно 5 цифр вместо всех шести", () => {
    // кейс из претензии: при 6 страницах показывались все 6 номеров
    render(
      <Pagination
        count={36}
        limit={6}
        page={1}
        onPageChange={() => undefined}
      />,
    );
    const numbers = screen.getAllByText(/^[0-9]+$/);
    expect(numbers).toHaveLength(5);
    expect(numbers.map((element) => element.textContent)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "6",
    ]);
    expect(screen.getByText("...")).toBeInTheDocument();
    expect(screen.queryByText("5")).not.toBeInTheDocument();
  });

  it("ровно 6 страниц, активная 4: окно прижимается к последней", () => {
    render(
      <Pagination
        count={36}
        limit={6}
        page={4}
        onPageChange={() => undefined}
      />,
    );
    const numbers = screen.getAllByText(/^[0-9]+$/);
    expect(numbers.map((element) => element.textContent)).toEqual([
      "1",
      "3",
      "4",
      "5",
      "6",
    ]);
    expect(screen.getByText("...")).toBeInTheDocument();
    expect(screen.getByText("4")).toHaveClass("paginationItemActive");
  });

  it("ровно 5 страниц: все номера без многоточия", () => {
    // граница: 5 <= 5 -> окна ещё нет, рендерятся все страницы
    render(
      <Pagination
        count={30}
        limit={6}
        page={3}
        onPageChange={() => undefined}
      />,
    );
    const numbers = screen.getAllByText(/^[0-9]+$/);
    expect(numbers).toHaveLength(5);
    expect(numbers.map((element) => element.textContent)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "5",
    ]);
    expect(screen.queryByText("...")).not.toBeInTheDocument();
  });

  it("таблица окон: края + соседи активной, добор со свободной стороны", () => {
    const cases: WindowCase[] = [
      { total: 2, active: 1, expected: [1, 2] },
      { total: 2, active: 2, expected: [1, 2] },
      { total: 3, active: 2, expected: [1, 2, 3] },
      { total: 5, active: 3, expected: [1, 2, 3, 4, 5] },
      { total: 6, active: 1, expected: [1, 2, 3, 4, "dots", 6] },
      { total: 6, active: 2, expected: [1, 2, 3, 4, "dots", 6] },
      { total: 6, active: 3, expected: [1, 2, 3, 4, "dots", 6] },
      { total: 6, active: 4, expected: [1, "dots", 3, 4, 5, 6] },
      { total: 6, active: 5, expected: [1, "dots", 3, 4, 5, 6] },
      { total: 6, active: 6, expected: [1, "dots", 3, 4, 5, 6] },
      { total: 10, active: 1, expected: [1, 2, 3, 4, "dots", 10] },
      { total: 10, active: 2, expected: [1, 2, 3, 4, "dots", 10] },
      { total: 10, active: 3, expected: [1, 2, 3, 4, "dots", 10] },
      { total: 10, active: 4, expected: [1, "dots", 3, 4, 5, "dots", 10] },
      { total: 10, active: 5, expected: [1, "dots", 4, 5, 6, "dots", 10] },
      { total: 10, active: 6, expected: [1, "dots", 5, 6, 7, "dots", 10] },
      { total: 10, active: 7, expected: [1, "dots", 6, 7, 8, "dots", 10] },
      { total: 10, active: 8, expected: [1, "dots", 7, 8, 9, 10] },
      { total: 10, active: 9, expected: [1, "dots", 7, 8, 9, 10] },
      { total: 10, active: 10, expected: [1, "dots", 7, 8, 9, 10] },
      { total: 30, active: 15, expected: [1, "dots", 14, 15, 16, "dots", 30] },
    ];
    for (const testCase of cases) {
      expect(
        renderWindow(testCase.total, testCase.active),
        `total=${String(testCase.total)} active=${String(testCase.active)}`,
      ).toEqual(testCase.expected);
    }
  });

  it("инварианты окна для всех пар total 2..30 x active 1..total", () => {
    for (let total = 2; total <= 30; total += 1) {
      for (let active = 1; active <= total; active += 1) {
        const markup = renderToStaticMarkup(
          <Pagination
            count={total * 6}
            limit={6}
            page={active}
            onPageChange={() => undefined}
          />,
        );
        const cells = parseWindowCells(markup);
        const numbers = cells.filter(
          (cell): cell is number => cell !== "dots",
        );
        const label = `total=${String(total)} active=${String(active)}: ${JSON.stringify(cells)}`;
        // максимум 5 номеров при любом числе страниц
        expect(numbers.length, label).toBeLessThanOrEqual(5);
        if (total <= 5) {
          // без многоточий: все страницы подряд
          expect(cells, label).toEqual(
            Array.from({ length: total }, (_unused, index) => index + 1),
          );
        } else {
          // первый: 1, последний: total
          expect(numbers[0], label).toBe(1);
          expect(numbers[numbers.length - 1], label).toBe(total);
          // активный присутствует
          expect(numbers.includes(active), label).toBe(true);
          // номера отсортированы по возрастанию без повторов
          let previous = 0;
          for (const pageNum of numbers) {
            expect(pageNum - previous, label).toBeGreaterThan(0);
            previous = pageNum;
          }
          // "..." ровно там, где соседние номера расходятся больше чем на 1:
          // не подряд и не на краях
          const rebuilt: (number | "dots")[] = [];
          let before = 0;
          for (const pageNum of numbers) {
            if (pageNum - before > 1) {
              rebuilt.push("dots");
            }
            rebuilt.push(pageNum);
            before = pageNum;
          }
          expect(cells, label).toEqual(rebuilt);
        }
      }
    }
  });

  it("клик по многоточию не вызывает onPageChange", async () => {
    // "...": декоративный элемент без обработчика клика
    const onPageChange = vi.fn();
    render(
      <Pagination
        count={720}
        limit={6}
        page={50}
        onPageChange={onPageChange}
      />,
    );
    const dots = screen.getAllByText("...");
    expect(dots).toHaveLength(2);
    for (const dot of dots) {
      // "..." скрыто от доступности и не является кнопкой
      expect(dot.tagName).toBe("DIV");
      expect(dot).toHaveAttribute("aria-hidden", "true");
      await userEvent.click(dot);
    }
    expect(onPageChange).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "..." })).toBeNull();
  });
});
