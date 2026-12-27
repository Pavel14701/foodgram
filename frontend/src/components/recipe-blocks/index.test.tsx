import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type {
  RecipeBlockOut,
  RecipeGalleryLayout,
  RecipeImageLayout,
} from "../../api";
import { blockViewsFromOuts } from "../../utils/recipe-blocks";
import { RecipeBlocks } from "./index";

/** Рендер с view-моделями из серверных блоков (как на странице рецепта). */
function renderBlocks(blocks: RecipeBlockOut[]): ReturnType<typeof render> {
  const views = blockViewsFromOuts(blocks);
  return render(<RecipeBlocks views={views} />);
}

function imageBlock(layout?: RecipeImageLayout): RecipeBlockOut {
  return {
    id: 2,
    kind: "image",
    order: 0,
    url: "https://storage.example.com/recipes/1/photo.avif",
    ...(layout !== undefined ? { layout } : {}),
  };
}

/** Галерея из трёх картинок с заданным вариантом показа. */
function galleryBlock(layout?: RecipeGalleryLayout): RecipeBlockOut {
  return {
    id: 6,
    kind: "gallery",
    order: 0,
    ...(layout !== undefined ? { layout } : {}),
    items: [
      { id: 61, url: "https://s.example/g1.avif", order: 0 },
      { id: 62, url: "https://s.example/g2.avif", order: 1 },
      { id: 63, url: "https://s.example/g3.avif", order: 2 },
    ],
  };
}

/** Трек карусели по нестингу (vite css-modules: нест scope-классов). */
function carouselTrack(): HTMLElement {
  const track = document.querySelector(".galleryCarouselTrack");
  if (!(track instanceof HTMLElement)) {
    throw new Error("не найден трек карусели");
  }
  return track;
}

describe("RecipeBlocks (единый рендерер блоков)", () => {
  it("пустой список блоков: ничего не рендерит", () => {
    const { container } = render(<RecipeBlocks views={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("text -> маркдаун (заголовки/жирный/курсив/список/цитата/ссылка), HTML нейтрализуется", () => {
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

  it("image -> одиночное фото с готовым url", () => {
    renderBlocks([imageBlock()]);
    const image = screen.getByRole("img", { name: "Фото рецепта" });
    expect(image.getAttribute("src")).toBe(
      "https://storage.example.com/recipes/1/photo.avif",
    );
  });

  it("image: класс по layout: normal (в том числе по умолчанию) и wide", () => {
    const { unmount } = renderBlocks([imageBlock()]);
    expect(screen.getByRole("img", { name: "Фото рецепта" }).className).toBe(
      "image imageNormal",
    );
    unmount();

    // layout не задан (старые рецепты) -> normal
    const noLayout = renderBlocks([imageBlock(undefined)]);
    expect(screen.getByRole("img", { name: "Фото рецепта" }).className).toBe(
      "image imageNormal",
    );
    noLayout.unmount();

    // wide = вся ширина секции: только базовый класс
    renderBlocks([imageBlock("wide")]);
    expect(screen.getByRole("img", { name: "Фото рецепта" }).className).toBe(
      "image",
    );
  });

  it("image: классы обтекания float_left / float_right", () => {
    const left = renderBlocks([imageBlock("float_left")]);
    expect(screen.getByRole("img", { name: "Фото рецепта" }).className).toBe(
      "image imageFloatLeft",
    );
    left.unmount();

    renderBlocks([imageBlock("float_right")]);
    expect(screen.getByRole("img", { name: "Фото рецепта" }).className).toBe(
      "image imageFloatRight",
    );
  });

  // Статические тесты стилей (.module.scss) перенесены в
  // src/test/styles-regressions.test.ts: здесь только рендер.

  it("video -> нативный <video controls> с файлом", () => {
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

  it("video_link (YouTube) -> личный iframe-embed", () => {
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

  it("video_link (не видео-хостинг) -> карточка-ссылка", () => {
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

  it("gallery -> uniform-сетка со всеми картинками", () => {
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

  it("gallery normal (по умолчанию): не фокусируемая группа (центр-ряд)", () => {
    renderBlocks([galleryBlock()]);
    expect(screen.getAllByRole("img", { name: "Фото рецепта" })).toHaveLength(
      3,
    );
    expect(
      screen.queryByRole("group", { name: "Галерея рецепта" }),
    ).toBeNull();
  });

  it("gallery strip: одна строка, все картинки, контейнер фокусируемый", () => {
    renderBlocks([galleryBlock("strip")]);
    const strip = screen.getByRole("group", { name: "Галерея рецепта" });
    expect(strip).toHaveAttribute("tabindex", "0");
    const images = within(strip).getAllByRole("img", { name: "Фото рецепта" });
    expect(images).toHaveLength(3);
    expect(images.map((image) => image.getAttribute("src"))).toEqual([
      "https://s.example/g1.avif",
      "https://s.example/g2.avif",
      "https://s.example/g3.avif",
    ]);
  });

  it("gallery carousel: слайды, точки по числу фото, стрелки", () => {
    renderBlocks([galleryBlock("carousel")]);
    const track = carouselTrack();
    expect(
      within(track).getAllByRole("img", { name: "Фото рецепта" }),
    ).toHaveLength(3);
    for (const index of [1, 2, 3]) {
      expect(
        screen.getByRole("button", { name: `Фото ${String(index)}` }),
      ).toBeInTheDocument();
    }
    expect(
      screen.getByRole("button", { name: "Предыдущее фото" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Следующее фото" }),
    ).toBeInTheDocument();
  });

  it("gallery carousel: клик «Следующее фото» листает трек через scrollTo", () => {
    renderBlocks([galleryBlock("carousel")]);
    const track = carouselTrack();
    Object.defineProperty(track, "clientWidth", {
      // eslint-disable-next-line id-denylist -- имя свойства дескриптора DOM
      value: 320,
      configurable: true,
    });
    const scrollToMock = vi.fn();
    track.scrollTo = scrollToMock;
    fireEvent.click(screen.getByRole("button", { name: "Следующее фото" }));
    expect(scrollToMock).toHaveBeenCalledTimes(1);
    expect(scrollToMock).toHaveBeenCalledWith({
      left: 320,
      behavior: "smooth",
    });
    // точки тоже листают
    fireEvent.click(screen.getByRole("button", { name: "Фото 3" }));
    expect(scrollToMock).toHaveBeenLastCalledWith({
      left: 640,
      behavior: "smooth",
    });
  });

  it("gallery carousel: индекс считывается со скролла (активная точка)", async () => {
    renderBlocks([galleryBlock("carousel")]);
    const track = carouselTrack();
    Object.defineProperty(track, "clientWidth", {
      // eslint-disable-next-line id-denylist -- имя свойства дескриптора DOM
      value: 300,
      configurable: true,
    });
    track.scrollLeft = 300;
    fireEvent.scroll(track);
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: "Фото 2" }).className,
      ).toContain("galleryCarouselDotActive");
    });
    expect(
      screen.getByRole("button", { name: "Фото 1" }).className,
    ).not.toContain("galleryCarouselDotActive");
  });

  it("gallery carousel с одним фото: картинка без стрелок и точек", () => {
    renderBlocks([
      {
        id: 7,
        kind: "gallery",
        order: 0,
        layout: "carousel",
        items: [{ id: 71, url: "https://s.example/single.avif", order: 0 }],
      },
    ]);
    expect(screen.getAllByRole("img", { name: "Фото рецепта" })).toHaveLength(
      1,
    );
    expect(
      screen.queryByRole("button", { name: "Предыдущее фото" }),
    ).toBeNull();
    expect(
      screen.queryByRole("button", { name: "Следующее фото" }),
    ).toBeNull();
    expect(screen.queryByRole("button", { name: "Фото 1" })).toBeNull();
  });

  it("gallery collage: первый тайл featured, n=3: сетка из двух колонок", () => {
    renderBlocks([galleryBlock("collage")]);
    const images = screen.getAllByRole("img", { name: "Фото рецепта" });
    expect(images).toHaveLength(3);
    expect(images[0]?.className).toContain("galleryCollageFeatured");
    expect(images[1]?.className).not.toContain("galleryCollageFeatured");
    const grid = images[0]?.parentElement;
    expect(grid?.className).toContain("galleryCollageTwo");
  });

  it("gallery collage n=4: сетка 2x2 равных, без featured", () => {
    renderBlocks([
      {
        id: 8,
        kind: "gallery",
        order: 0,
        layout: "collage",
        items: [
          { id: 81, url: "https://s.example/c1.avif", order: 0 },
          { id: 82, url: "https://s.example/c2.avif", order: 1 },
          { id: 83, url: "https://s.example/c3.avif", order: 2 },
          { id: 84, url: "https://s.example/c4.avif", order: 3 },
        ],
      },
    ]);
    const images = screen.getAllByRole("img", { name: "Фото рецепта" });
    expect(images).toHaveLength(4);
    for (const image of images) {
      expect(image.className).not.toContain("galleryCollageFeatured");
    }
    const grid = images[0]?.parentElement;
    expect(grid?.className).toContain("galleryCollageTwo");
  });

  it("gallery collage n=5: три колонки и featured первым", () => {
    renderBlocks([
      {
        id: 9,
        kind: "gallery",
        order: 0,
        layout: "collage",
        items: [
          { id: 91, url: "https://s.example/d1.avif", order: 0 },
          { id: 92, url: "https://s.example/d2.avif", order: 1 },
          { id: 93, url: "https://s.example/d3.avif", order: 2 },
          { id: 94, url: "https://s.example/d4.avif", order: 3 },
          { id: 95, url: "https://s.example/d5.avif", order: 4 },
        ],
      },
    ]);
    const images = screen.getAllByRole("img", { name: "Фото рецепта" });
    expect(images).toHaveLength(5);
    expect(images[0]?.className).toContain("galleryCollageFeatured");
    const grid = images[0]?.parentElement;
    expect(grid?.className).not.toContain("galleryCollageTwo");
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
