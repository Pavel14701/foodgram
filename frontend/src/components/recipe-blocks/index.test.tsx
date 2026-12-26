import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { RecipeBlockOut } from "../../api";
import { blockViewsFromOuts } from "../../utils/recipe-blocks";
import { RecipeBlocks } from "./index";

/** Рендер с view-моделями из серверных блоков (как на странице рецепта). */
function renderBlocks(blocks: RecipeBlockOut[]): ReturnType<typeof render> {
  const views = blockViewsFromOuts(blocks);
  return render(<RecipeBlocks views={views} />);
}

describe("RecipeBlocks (единый рендерер блоков)", () => {
  it("пустой список блоков — ничего не рендерит", () => {
    const { container } = render(<RecipeBlocks views={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("text → маркдаун (заголовки/жирный/курсив/список/цитата/ссылка), HTML нейтрализуется", () => {
    const markdown = [
      "## Шаг 1",
      "",
      "**Жарить** *лук* и [морковь](https://example.com)",
      "",
      "- пункт",
      "",
      "> цитата",
      "",
      "<script>alert(1)</script>",
    ].join("\n");
    renderBlocks([
      {
        id: 1,
        kind: "text",
        order: 0,
        text: markdown,
      },
    ]);
    expect(
      screen.getByRole("heading", { level: 2, name: "Шаг 1" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Жарить", { selector: "strong" }),
    ).toBeInTheDocument();
    expect(screen.getByText("лук", { selector: "em" })).toBeInTheDocument();
    expect(
      screen.getByText("морковь", { selector: "a" }).getAttribute("href"),
    ).toBe("https://example.com");
    expect(screen.getByText("пункт", { selector: "li" })).toBeInTheDocument();
    // react-markdown оборачивает содержимое цитаты в <p>
    expect(
      screen.getByText("цитата", { selector: "blockquote p" }),
    ).toBeInTheDocument();
    expect(document.querySelector("script")).toBeNull();
  });

  it("image → одиночное фото с готовым url", () => {
    renderBlocks([
      {
        id: 2,
        kind: "image",
        order: 0,
        url: "https://storage.example.com/recipes/1/photo.avif",
      },
    ]);
    const image = screen.getByRole("img", { name: "Фото рецепта" });
    expect(image.getAttribute("src")).toBe(
      "https://storage.example.com/recipes/1/photo.avif",
    );
  });

  it("video → нативный <video controls> с файлом", () => {
    renderBlocks([
      {
        id: 3,
        kind: "video",
        order: 0,
        url: "https://storage.example.com/recipes/1/clip.mp4",
      },
    ]);
    const video = document.querySelector("video");
    expect(video).not.toBeNull();
    expect(video?.getAttribute("src")).toBe(
      "https://storage.example.com/recipes/1/clip.mp4",
    );
    expect(video?.hasAttribute("controls")).toBe(true);
  });

  it("video_link (YouTube) → приватный iframe-embed", () => {
    renderBlocks([
      {
        id: 4,
        kind: "video_link",
        order: 0,
        url: "https://www.youtube.com/watch?v=gKQHCU-8Hgw",
      },
    ]);
    const iframe = document.querySelector("iframe");
    expect(iframe).not.toBeNull();
    expect(iframe?.getAttribute("src")).toBe(
      "https://www.youtube-nocookie.com/embed/gKQHCU-8Hgw",
    );
  });

  it("video_link (не видео-хостинг) → карточка-ссылка", () => {
    renderBlocks([
      {
        id: 5,
        kind: "video_link",
        order: 0,
        url: "https://rutube.ru/video/abc/",
      },
    ]);
    expect(document.querySelector("iframe")).toBeNull();
    const link = screen.getByText("Смотреть видео").closest("a");
    expect(link?.getAttribute("href")).toBe("https://rutube.ru/video/abc/");
    expect(link?.getAttribute("target")).toBe("_blank");
    expect(screen.getByText("rutube.ru")).toBeInTheDocument();
  });

  it("gallery → uniform-сетка со всеми картинками", () => {
    renderBlocks([
      {
        id: 6,
        kind: "gallery",
        order: 0,
        items: [
          { id: 61, url: "https://s.example/g1.avif", order: 0 },
          { id: 62, url: "https://s.example/g2.avif", order: 1 },
          { id: 63, url: "https://s.example/g3.avif", order: 2 },
        ],
      },
    ]);
    const images = screen.getAllByRole("img", { name: "Фото рецепта" });
    expect(images).toHaveLength(3);
    expect(images.map((image) => image.getAttribute("src"))).toEqual([
      "https://s.example/g1.avif",
      "https://s.example/g2.avif",
      "https://s.example/g3.avif",
    ]);
  });

  it("блоки рендерятся по порядку order независимо от порядка массива", () => {
    renderBlocks([
      { id: 9, kind: "text", order: 2, text: "Текст-второй" },
      { id: 8, kind: "text", order: 1, text: "Текст-первый" },
    ]);
    const paragraphs = screen.getAllByText(/^Текст-/);
    expect(paragraphs[0]?.textContent).toBe("Текст-первый");
    expect(paragraphs[1]?.textContent).toBe("Текст-второй");
  });
});
