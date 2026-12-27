import cn from "classnames";
import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent, ReactElement } from "react";
import { Icons } from "../icons";
import type { GalleryImageView } from "../../utils/recipe-blocks";
import styles from "./recipe-blocks.module.scss";

/**
 * Варианты показа блока-галереи, кроме normal (центрированный ряд: он
 * живёт в index.tsx): strip: горизонтальная лента с прокруткой,
 * carousel: карусель по одному фото, collage: коллаж-сетка с крупным
 * первым фото. Используются единым рендерером (страница рецепта и
 * предпросмотр формы), поэтому превью выглядит как опубликованная страница.
 */

/** alt картинок: как у остальных картинок галереи. */
const GALLERY_IMAGE_ALT = "Фото рецепта";

interface GalleryVariantProps {
  /** Картинки галереи в порядке показа. */
  images: readonly GalleryImageView[];
}

/**
 * strip: одна строка с горизонтальной прокруткой и scroll-snap.
 * Контейнер фокусируемый: стрелки клавиатуры листают ленту.
 */
export function GalleryStrip({ images }: GalleryVariantProps): ReactElement {
  const trackRef = useRef<HTMLDivElement | null>(null);

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>): void => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") {
      return;
    }
    const track = trackRef.current;
    if (track === null) {
      return;
    }
    event.preventDefault();
    const direction = event.key === "ArrowRight" ? 1 : -1;
    track.scrollBy({
      left: direction * track.clientWidth,
      behavior: "smooth",
    });
  };

  return (
    <div
      ref={trackRef}
      className={styles.galleryStrip}
      role="group"
      aria-label="Галерея рецепта"
      tabIndex={0}
      onKeyDown={handleKeyDown}
    >
      {images.map((image) => (
        <img
          key={image.key}
          src={image.url}
          alt={GALLERY_IMAGE_ALT}
          className={styles.galleryStripImage}
          loading="lazy"
        />
      ))}
    </div>
  );
}

/**
 * carousel: по одному фото в кадре 3:2, листание стрелками по краям и
 * точками под кадром; индекс считывается со скролла трека. Автопрокрутки
 * нет. Одно фото: просто картинка без стрелок и точек.
 */
export function GalleryCarousel({
  images,
}: GalleryVariantProps): ReactElement {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const rafRef = useRef<number | null>(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const count = images.length;

  const scrollToIndex = (index: number): void => {
    const track = trackRef.current;
    if (track === null) {
      return;
    }
    const bounded = Math.max(0, Math.min(index, count - 1));
    track.scrollTo({
      left: bounded * track.clientWidth,
      behavior: "smooth",
    });
  };

  // Текущий индекс: из скролла трека, слушаем scroll и читаем позицию в
  // requestAnimationFrame (событие scrollend поддержано не везде).
  useEffect(() => {
    const track = trackRef.current;
    if (track === null || count === 0) {
      return undefined;
    }
    const handleScroll = (): void => {
      if (rafRef.current !== null) {
        return;
      }
      rafRef.current = window.requestAnimationFrame(() => {
        rafRef.current = null;
        const element = trackRef.current;
        if (element === null || element.clientWidth === 0) {
          return;
        }
        const position = element.scrollLeft / element.clientWidth;
        if (!Number.isFinite(position)) {
          return;
        }
        const index = Math.max(0, Math.min(Math.round(position), count - 1));
        setActiveIndex(index);
      });
    };
    track.addEventListener("scroll", handleScroll);
    return () => {
      track.removeEventListener("scroll", handleScroll);
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, [count]);

  const single = images[0];
  if (count <= 1 && single !== undefined) {
    return (
      <div className={styles.galleryCarouselFrame}>
        <img
          src={single.url}
          alt={GALLERY_IMAGE_ALT}
          className={styles.galleryCarouselImage}
          loading="lazy"
        />
      </div>
    );
  }

  return (
    <div className={styles.galleryCarousel}>
      <div className={styles.galleryCarouselFrame}>
        <div ref={trackRef} className={styles.galleryCarouselTrack}>
          {images.map((image) => (
            <div key={image.key} className={styles.galleryCarouselSlide}>
              <img
                src={image.url}
                alt={GALLERY_IMAGE_ALT}
                className={styles.galleryCarouselImage}
                loading="lazy"
              />
            </div>
          ))}
        </div>
        <button
          type="button"
          title="Предыдущее фото"
          aria-label="Предыдущее фото"
          className={cn(
            styles.galleryCarouselArrow,
            styles.galleryCarouselArrowPrev,
          )}
          onClick={() => {
            scrollToIndex(activeIndex - 1);
          }}
        >
          <Icons.ArrowLeftIcon />
        </button>
        <button
          type="button"
          title="Следующее фото"
          aria-label="Следующее фото"
          className={cn(
            styles.galleryCarouselArrow,
            styles.galleryCarouselArrowNext,
          )}
          onClick={() => {
            scrollToIndex(activeIndex + 1);
          }}
        >
          <Icons.ArrowRightIcon />
        </button>
      </div>
      <div className={styles.galleryCarouselDots}>
        {images.map((image, index) => (
          <button
            key={image.key}
            type="button"
            title={`Фото ${String(index + 1)}`}
            aria-label={`Фото ${String(index + 1)}`}
            className={cn(styles.galleryCarouselDot, {
              [styles.galleryCarouselDotActive]: index === activeIndex,
            })}
            onClick={() => {
              scrollToIndex(index);
            }}
          />
        ))}
      </div>
    </div>
  );
}

/**
 * collage: сетка с растянутым 2x2 первым фото. Частные случаи: n=2: два
 * равных тайла, n=4: сетка 2x2 равных (первый не растягивается), одно
 * фото: обычная картинка в центрированном ряду.
 */
export function GalleryCollage({ images }: GalleryVariantProps): ReactElement {
  const count = images.length;
  const twoColumns = count === 2 || count === 3 || count === 4;
  const featured = count === 3 || count >= 5;

  const single = images[0];
  if (count <= 1 && single !== undefined) {
    return (
      <div className={styles.gallery}>
        <img
          src={single.url}
          alt={GALLERY_IMAGE_ALT}
          className={styles.galleryImage}
          loading="lazy"
        />
      </div>
    );
  }

  return (
    <div
      className={cn(styles.galleryCollage, {
        [styles.galleryCollageTwo]: twoColumns,
      })}
    >
      {images.map((image, index) => (
        <img
          key={image.key}
          src={image.url}
          alt={GALLERY_IMAGE_ALT}
          className={cn(styles.galleryCollageImage, {
            [styles.galleryCollageFeatured]: featured && index === 0,
          })}
          loading="lazy"
        />
      ))}
    </div>
  );
}
