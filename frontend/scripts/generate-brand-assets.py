# -*- coding: utf-8 -*-
"""Генерация PNG-брендинга Foodgram из примитивов Pillow.

Рисует напрямую кружками (без растеризации SVG):
  - favicon-32.png / favicon-192.png  — тёмная сковорода-«о» с оранжевым центром
  - apple-touch-icon.png (180)        — то же на белой подложке (iOS не любит прозрачность)
  - og.png (1200x630)                 — тёмная плашка с лого и словом «Foodgram»

Запуск: python scripts/generate-brand-assets.py
Зависимости: Pillow.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"

BLACK = (0, 0, 0, 255)
ORANGE = (255, 132, 19, 255)
WHITE = (255, 255, 255, 255)
GRAY = (133, 131, 131, 255)

# Геометрия сковороды-«о» (в долях от размера иконки)
STICK_WIDTH_RATIO = 0.08
PAN_RADIUS_RATIO = 0.375
DOT_RADIUS_RATIO = 0.17


def draw_pan_logo(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    unit: float,
    pan_color: tuple[int, int, int, int] = BLACK,
) -> None:
    """Сковорода-«о» из лого: скрещённые приборы + тёмный круг с оранжевым центром.

    unit — масштабный коэффициент (обычно == размер стороны иконки).
    На тёмной плашке (og.png) сковорода рисуется светлой — иначе не видна.
    """
    stick_width = max(1, round(unit * STICK_WIDTH_RATIO))
    # скрещённые приборы над сковородой (как в logo-header.png)
    spread = unit * 0.17
    top = cy - unit * 0.5
    draw.line(
        (cx - spread, top, cx + spread, cy - unit * 0.08),
        fill=pan_color,
        width=stick_width,
    )
    draw.line(
        (cx + spread, top, cx - spread, cy - unit * 0.08),
        fill=pan_color,
        width=stick_width,
    )
    # сковорода
    pan_radius = unit * PAN_RADIUS_RATIO
    draw.ellipse(
        (
            cx - pan_radius,
            cy + unit * 0.05 - pan_radius,
            cx + pan_radius,
            cy + unit * 0.05 + pan_radius,
        ),
        fill=pan_color,
    )
    # оранжевый центр
    dot_radius = unit * DOT_RADIUS_RATIO
    draw.ellipse(
        (
            cx - dot_radius,
            cy + unit * 0.05 - dot_radius,
            cx + dot_radius,
            cy + unit * 0.05 + dot_radius,
        ),
        fill=ORANGE,
    )


def render_icon(size: int, background: tuple[int, int, int, int]) -> Image.Image:
    scale = 4  # рисуем в 4x и уменьшаем — сглаживает края
    big = size * scale
    image = Image.new("RGBA", (big, big), background)
    draw = ImageDraw.Draw(image)
    draw_pan_logo(draw, cx=big / 2, cy=big * 0.56, unit=big * 0.72)
    return image.resize((size, size), Image.LANCZOS)


def load_bold_font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in (
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def render_og_image() -> Image.Image:
    width, height = 1200, 630
    image = Image.new("RGB", (width, height), BLACK)
    draw = ImageDraw.Draw(image)

    # Лого-сковорода: на тёмной плашке — белая, чтобы читалась
    draw_pan_logo(draw, cx=600, cy=205, unit=240, pan_color=WHITE)

    title_font = load_bold_font(150)
    subtitle_font = load_bold_font(38)

    title = "Foodgram"
    title_box = draw.textbbox((0, 0), title, font=title_font)
    title_width = title_box[2] - title_box[0]
    draw.text(
        ((width - title_width) / 2 - title_box[0], 330),
        title,
        font=title_font,
        fill=WHITE,
    )

    subtitle = "продуктовый помощник"
    subtitle_box = draw.textbbox((0, 0), subtitle, font=subtitle_font)
    subtitle_width = subtitle_box[2] - subtitle_box[0]
    draw.text(
        ((width - subtitle_width) / 2 - subtitle_box[0], 520),
        subtitle,
        font=subtitle_font,
        fill=GRAY,
    )
    return image


def main() -> None:
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)

    render_icon(32, (0, 0, 0, 0)).save(PUBLIC_DIR / "favicon-32.png")
    render_icon(192, (0, 0, 0, 0)).save(PUBLIC_DIR / "favicon-192.png")
    # apple-touch-icon: непрозрачная белая подложка (iOS не любит прозрачность)
    render_icon(180, WHITE).save(PUBLIC_DIR / "apple-touch-icon.png")
    render_og_image().save(PUBLIC_DIR / "og.png")
    print(f"OK: favicon-32.png, favicon-192.png, apple-touch-icon.png, og.png -> {PUBLIC_DIR}")


if __name__ == "__main__":
    main()
