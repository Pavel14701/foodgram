import { describe, expect, it } from "vitest";
import { parseVideoUrl } from "./video-links";

describe("parseVideoUrl (youtube/vimeo)", () => {
  it("youtube watch -> личный nocookie-embed", () => {
    const embed = parseVideoUrl("https://www.youtube.com/watch?v=dQw4w9WgXcQ");
    expect(embed).not.toBeNull();
    expect(embed?.provider).toBe("youtube");
    expect(embed?.embedUrl).toBe(
      "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
    );
    expect(embed?.originalUrl).toBe(
      "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    );
  });

  it("youtu.be -> youtube embed", () => {
    const embed = parseVideoUrl("https://youtu.be/dQw4w9WgXcQ");
    expect(embed?.provider).toBe("youtube");
    expect(embed?.embedUrl).toBe(
      "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
    );
  });

  it("youtube shorts -> youtube embed", () => {
    const embed = parseVideoUrl("https://www.youtube.com/shorts/abc123_-XYZ");
    expect(embed?.provider).toBe("youtube");
    expect(embed?.embedUrl).toBe(
      "https://www.youtube-nocookie.com/embed/abc123_-XYZ",
    );
  });

  it("youtube embed-путь -> youtube embed", () => {
    const embed = parseVideoUrl(
      "https://www.youtube.com/embed/dQw4w9WgXcQ?start=30",
    );
    expect(embed?.embedUrl).toBe(
      "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
    );
  });

  it("youtube watch без v= -> null", () => {
    expect(parseVideoUrl("https://www.youtube.com/watch?list=abc")).toBeNull();
  });

  it("vimeo -> player-embed", () => {
    const embed = parseVideoUrl("https://vimeo.com/76979871");
    expect(embed?.provider).toBe("vimeo");
    expect(embed?.embedUrl).toBe("https://player.vimeo.com/video/76979871");
  });

  it("vimeo channels/{name}/{id} -> player-embed", () => {
    const embed = parseVideoUrl(
      "https://vimeo.com/channels/staffpicks/76979871",
    );
    expect(embed?.embedUrl).toBe("https://player.vimeo.com/video/76979871");
  });

  it("player.vimeo.com/video/{id} -> player-embed", () => {
    const embed = parseVideoUrl("https://player.vimeo.com/video/76979871");
    expect(embed?.provider).toBe("vimeo");
    expect(embed?.embedUrl).toBe("https://player.vimeo.com/video/76979871");
  });

  it("не видео-ссылка -> null (карточка-ссылка)", () => {
    expect(parseVideoUrl("https://example.com/some-video")).toBeNull();
    expect(parseVideoUrl("https://rutube.ru/video/abc/")).toBeNull();
  });

  it("мусор и не-https протоколы -> null", () => {
    expect(parseVideoUrl("не ссылка")).toBeNull();
    expect(parseVideoUrl("")).toBeNull();
    expect(parseVideoUrl("ftp://youtu.be/dQw4w9WgXcQ")).toBeNull();
  });

  it("youtube без id пути -> null", () => {
    expect(parseVideoUrl("https://www.youtube.com/")).toBeNull();
  });
});
