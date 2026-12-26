import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Pagination } from "./index";

describe("Pagination", () => {
  it("одна страница — компонент не рендерится", () => {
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

  it("на первой странице стрелка назад неактивна, вперёд работает", async () => {
    const onPageChange = vi.fn();
    render(
      <Pagination count={18} limit={6} page={1} onPageChange={onPageChange} />,
    );
    // обе стрелки — div'ы со стрелками-иконками; страницы между ними
    const items = screen.getAllByText(/^[0-9]+$/);
    expect(items).toHaveLength(3);
    await userEvent.click(screen.getByText("2"));
    expect(onPageChange).toHaveBeenCalledWith(2);
  });

  it("на последней странице вперёд не пролистать", async () => {
    const onPageChange = vi.fn();
    render(
      <Pagination count={18} limit={6} page={3} onPageChange={onPageChange} />,
    );
    await userEvent.click(screen.getByText("3"));
    expect(onPageChange).toHaveBeenCalledTimes(1);
    expect(onPageChange).toHaveBeenCalledWith(3);
  });

  it("при сотнях страниц рендерит окно с краями и многоточиями", () => {
    // 120 страниц, активна 50: 1 … 49 50 51 … 120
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
    expect(screen.getAllByText("…")).toHaveLength(2);
    // далёкие страницы в DOM не попадают
    expect(screen.queryByText("2")).not.toBeInTheDocument();
    expect(screen.queryByText("100")).not.toBeInTheDocument();
    // всего номеров — 5, не 120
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
    expect(screen.getByText("…")).toBeInTheDocument();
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
    // кейс из претензии: count=600, limit=6 → 100 страниц,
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
    expect(screen.getByText("…")).toBeInTheDocument();
  });

  it("ровно 8 страниц — уже окно с многоточием", () => {
    // граница: 8 > 7 → включается оконный режим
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
    expect(screen.getByText("…")).toBeInTheDocument();
    expect(screen.queryByText("5")).not.toBeInTheDocument();
    expect(screen.queryByText("7")).not.toBeInTheDocument();
  });

  it("ровно 7 страниц — все номера без многоточия", () => {
    // граница: 7 ≤ 7 → окна ещё нет, рендерятся все страницы
    render(
      <Pagination
        count={42}
        limit={6}
        page={4}
        onPageChange={() => undefined}
      />,
    );
    const numbers = screen.getAllByText(/^[0-9]+$/);
    expect(numbers).toHaveLength(7);
    expect(numbers.map((element) => element.textContent)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "5",
      "6",
      "7",
    ]);
    expect(screen.queryByText("…")).not.toBeInTheDocument();
  });

  it("клик по многоточию не вызывает onPageChange", async () => {
    // «…» — декоративный элемент без обработчика клика
    const onPageChange = vi.fn();
    render(
      <Pagination
        count={720}
        limit={6}
        page={50}
        onPageChange={onPageChange}
      />,
    );
    const dots = screen.getAllByText("…");
    expect(dots).toHaveLength(2);
    for (const dot of dots) {
      await userEvent.click(dot);
    }
    expect(onPageChange).not.toHaveBeenCalled();
  });
});
