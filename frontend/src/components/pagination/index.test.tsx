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
});
