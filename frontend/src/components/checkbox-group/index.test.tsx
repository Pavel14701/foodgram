import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CheckboxGroup } from "./index";

const TAGS = [
  { id: 1, name: "Завтрак", value: true },
  { id: 2, name: "Обед", value: false },
  { id: 3, name: "Ужин", value: true },
];

describe("CheckboxGroup", () => {
  it("рендерит все значения", () => {
    render(<CheckboxGroup values={TAGS} handleChange={() => undefined} />);
    expect(screen.getByText("Завтрак")).toBeInTheDocument();
    expect(screen.getByText("Обед")).toBeInTheDocument();
    expect(screen.getByText("Ужин")).toBeInTheDocument();
  });

  it("клик вызывает handleChange с id значения", async () => {
    const handleChange = vi.fn();
    render(<CheckboxGroup values={TAGS} handleChange={handleChange} />);
    await userEvent.click(screen.getByText("Обед"));
    expect(handleChange).toHaveBeenCalledWith(2);
  });

  it("пустой список с emptyText показывает заглушку", () => {
    render(
      <CheckboxGroup
        values={[]}
        emptyText="Нет загруженных тегов"
        handleChange={() => undefined}
      />,
    );
    expect(screen.getByText("Нет загруженных тегов")).toBeInTheDocument();
  });

  it("label выводится как заголовок группы", () => {
    render(
      <CheckboxGroup
        label="Теги"
        values={TAGS}
        handleChange={() => undefined}
      />,
    );
    expect(screen.getByText("Теги")).toBeInTheDocument();
  });
});
