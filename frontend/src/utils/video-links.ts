/**
 * Разбор ссылок на видео (YouTube / Vimeo) для вложений типа "link":
 * если ссылка опознана — возвращаем приватный (nocookie/player) embed-URL
 * для iframe; иначе `null` — ссылка показывается обычной карточкой.
 */

export type VideoProvider = "youtube" | "vimeo";

export interface VideoEmbed {
  provider: VideoProvider;
  /** URL для src приватного iframe-плеера. */
  embedUrl: string;
  /** Исходная ссылка (для «Смотреть видео» на площадке). */
  originalUrl: string;
}

const YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "music.youtube.com",
  "youtube-nocookie.com",
  "www.youtube-nocookie.com",
]);

const YOUTUBE_ID_PATTERN = /^[A-Za-z0-9_-]{6,20}$/;
const YOUTUBE_PATH_PATTERN =
  /^\/(?:shorts|embed|live|v)\/([A-Za-z0-9_-]{6,20})/;
const VIMEO_ID_PATTERN = /^(\d{6,12})$/;

function toYouTubeEmbed(videoId: string, originalUrl: string): VideoEmbed {
  return {
    provider: "youtube",
    // Приватный плеер: youtube-nocookie.com не ставит трекинговые cookie.
    embedUrl: `https://www.youtube-nocookie.com/embed/${videoId}`,
    originalUrl,
  };
}

function toVimeoEmbed(videoId: string, originalUrl: string): VideoEmbed {
  return {
    provider: "vimeo",
    embedUrl: `https://player.vimeo.com/video/${videoId}`,
    originalUrl,
  };
}

/** Разбирает https-ссылку на YouTube/Vimeo; не видео-URL → null. */
export function parseVideoUrl(rawUrl: string): VideoEmbed | null {
  let url: URL;
  try {
    url = new URL(rawUrl);
  } catch {
    return null;
  }
  if (url.protocol !== "https:" && url.protocol !== "http:") {
    return null;
  }

  const host = url.hostname.toLowerCase();

  if (YOUTUBE_HOSTS.has(host)) {
    const queryId = url.searchParams.get("v");
    if (queryId !== null && YOUTUBE_ID_PATTERN.test(queryId)) {
      return toYouTubeEmbed(queryId, rawUrl);
    }
    const pathMatch = YOUTUBE_PATH_PATTERN.exec(url.pathname);
    const pathId = pathMatch?.[1];
    if (pathId !== undefined && pathId !== "") {
      return toYouTubeEmbed(pathId, rawUrl);
    }
    return null;
  }

  if (host === "youtu.be") {
    const videoId = url.pathname.slice(1);
    if (YOUTUBE_ID_PATTERN.test(videoId)) {
      return toYouTubeEmbed(videoId, rawUrl);
    }
    return null;
  }

  if (host === "vimeo.com" || host === "www.vimeo.com") {
    // vimeo.com/{id}, vimeo.com/channels/{name}/{id}, vimeo.com/groups/{name}/videos/{id}
    const segments = url.pathname.split("/").filter((part) => part !== "");
    const lastSegment = segments.at(-1);
    if (lastSegment !== undefined && VIMEO_ID_PATTERN.test(lastSegment)) {
      return toVimeoEmbed(lastSegment, rawUrl);
    }
    return null;
  }

  if (host === "player.vimeo.com") {
    // player.vimeo.com/video/{id}
    const pathMatch = /^\/video\/(\d{6,12})/.exec(url.pathname);
    const videoId = pathMatch?.[1];
    if (videoId !== undefined && videoId !== "") {
      return toVimeoEmbed(videoId, rawUrl);
    }
    return null;
  }

  return null;
}
