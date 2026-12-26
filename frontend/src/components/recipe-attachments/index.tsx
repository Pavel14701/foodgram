import type { ReactElement } from "react";
import type { RecipeAttachmentOut } from "../../api";
import { parseVideoUrl } from "../../utils/video-links";
import { Icons } from "../icons";
import styles from "./recipe-attachments.module.scss";

/**
 * Вложения рецепта на странице рецепта (после текста):
 * - kind="image" — галерея изображений;
 * - kind="video" — видеофайл в нативном <video controls>;
 * - kind="link" — YouTube/Vimeo → приватный iframe-embed (nocookie/player),
 *   остальные ссылки — карточка «Смотреть видео».
 */
export function RecipeAttachments({
  attachments,
}: {
  attachments: readonly RecipeAttachmentOut[];
}): ReactElement | null {
  if (attachments.length === 0) {
    return null;
  }

  const images = attachments.filter(
    (attachment) => attachment.kind === "image",
  );
  const videos = attachments.filter(
    (attachment) => attachment.kind === "video",
  );
  const links = attachments.filter((attachment) => attachment.kind === "link");

  if (images.length === 0 && videos.length === 0 && links.length === 0) {
    return null;
  }

  return (
    <div className={styles.attachments}>
      {images.length > 0 && (
        <div className={styles.gallery}>
          {images.map((attachment) => (
            <img
              key={attachment.id}
              src={attachment.url}
              alt="Фото рецепта"
              className={styles.gallery__item}
              loading="lazy"
            />
          ))}
        </div>
      )}

      {videos.map((attachment) => (
        <video
          key={attachment.id}
          src={attachment.url}
          controls
          preload="metadata"
          className={styles.video}
        >
          <track kind="captions" />
        </video>
      ))}

      {links.map((attachment) => (
        <VideoLinkItem key={attachment.id} url={attachment.url} />
      ))}
    </div>
  );
}

/** Ссылка на видео: YouTube/Vimeo — приватный embed, остальное — карточка. */
function VideoLinkItem({ url }: { url: string }): ReactElement {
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
      <Icons.PlayIcon className={styles.linkCard__icon} />
      <span className={styles.linkCard__text}>
        <span className={styles.linkCard__host}>{host}</span>
        <span className={styles.linkCard__cta}>Смотреть видео</span>
      </span>
    </a>
  );
}

export default RecipeAttachments;
