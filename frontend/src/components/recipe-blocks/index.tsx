import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeSanitize from "rehype-sanitize";
import cn from "classnames";
import type { ReactElement } from "react";
import type { RecipeLayout } from "../../api";
import type { RecipeBlockView } from "../../utils/recipe-blocks";
import { parseVideoUrl } from "../../utils/video-links";
import { Icons } from "../icons";
import { GalleryCarousel, GalleryCollage, GalleryStrip } from "./gallery";
import styles from "./recipe-blocks.module.scss";

/**
 * Модификатор класса фото по варианту разметки. wide: сам базовый
 * `.image` (вся ширина секции), поэтому в карте его нет. normal:
 * обычная ширина по центру, float_left/float_right: обтекание текстом.
 * (gallery-варианты strip/carousel/collage обрабатываются до этой карты.)
 */
const IMAGE_CLASS_BY_LAYOUT: Partial<Record<RecipeLayout, string>> = {
  normal: styles.imageNormal,
  float_left: styles.imageFloatLeft,
  float_right: styles.imageFloatRight,
};

/**
 * Единый рендерер блоков контента рецепта: используется и на странице
 * рецепта, и в предпросмотре формы: превью выглядит ровно как
 * опубликованная страница. Блоки рендерятся потоком в порядке следования
 * массива (на странице он уже отсортирован по `order`):
 * - text -> markdown (react-markdown + remark-gfm, HTML нейтрализует
 *   rehype-sanitize);
 * - image -> одиночное фото; вариант разметки `layout`. normal: в
 *   читабельной колонке 680px по центру секции, wide: вся ширина секции
 *   (full-bleed), float_left/right: фото 306px (45% колонки 680px) с
 *   обтеканием следующим текстом (на мобильных обтекание отменяется);
 * - video -> видеофайл в нативном <video controls>;
 * - video_link -> YouTube/Vimeo -> закрытый iframe-embed (парсер
 *   utils/video-links), остальные ссылки: карточка "Смотреть видео";
 * - gallery -> по варианту `layout`. normal: центрированный ряд по
 *   натуральным пропорциям (баг №14), strip/carousel/collage: компоненты
 *   gallery.tsx (лента / карусель / коллаж).
 */
export function RecipeBlocks({
  views,
}: {
  views: readonly RecipeBlockView[];
}): ReactElement | null {
  if (views.length === 0) {
    return null;
  }
  return (
    <div className={styles.blocks}>
      {views.map((view) => (
        <RecipeBlock key={view.key} view={view} />
      ))}
    </div>
  );
}

function RecipeBlock({
  view,
}: {
  view: RecipeBlockView;
}): ReactElement | null {
  switch (view.kind) {
    case "text": {
      // react-markdown v10 не принимает className: оборачиваем в блок.
      return (
        <div className={styles.text}>
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            rehypePlugins={[rehypeSanitize]}
          >
            {view.text}
          </ReactMarkdown>
        </div>
      );
    }
    case "image": {
      const layoutClass = IMAGE_CLASS_BY_LAYOUT[view.layout];
      return (
        <img
          src={view.url}
          alt="Фото рецепта"
          className={cn(styles.image, layoutClass)}
          loading="lazy"
        />
      );
    }
    case "video":
      return (
        <video
          src={view.url}
          controls
          preload="metadata"
          className={styles.video}
        >
          <track kind="captions" />
        </video>
      );
    case "video_link":
      return <VideoLinkBlock url={view.url} />;
    case "gallery": {
      // Вариант показа strip/carousel/collage: отдельные компоненты
      // (gallery.tsx), normal: центрированный ряд по натуральным пропорциям.
      if (view.layout === "strip") {
        return <GalleryStrip images={view.galleryUrls} />;
      }
      if (view.layout === "carousel") {
        return <GalleryCarousel images={view.galleryUrls} />;
      }
      if (view.layout === "collage") {
        return <GalleryCollage images={view.galleryUrls} />;
      }
      return (
        <div className={styles.gallery}>
          {view.galleryUrls.map((image) => (
            <img
              key={image.key}
              src={image.url}
              alt="Фото рецепта"
              className={styles.galleryImage}
              loading="lazy"
            />
          ))}
        </div>
      );
    }
  }
}

/** Ссылка на видео. YouTube/Vimeo: закрытый embed, остальное: карточка. */
function VideoLinkBlock({ url }: { url: string }): ReactElement {
  const embed = parseVideoUrl(url);
  if (embed !== null) {
    return (
      <div className={styles.embed}>
        <iframe
          src={embed.embedUrl}
          title="Видео по ссылке"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen"
          allowFullScreen
          loading="lazy"
          referrerPolicy="strict-origin-when-cross-origin"
        />
      </div>
    );
  }

  let host = url;
  try {
    host = new URL(url).hostname;
  } catch {
    // оставляем сырую строку, если URL не распарсился
  }

  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className={styles.linkCard}
    >
      <Icons.PlayIcon className={styles.linkCardIcon} />
      <span className={styles.linkCardText}>
        <span className={styles.linkCardHost}>{host}</span>
        <span className={styles.linkCardCta}>Смотреть видео</span>
      </span>
    </a>
  );
}

export default RecipeBlocks;
