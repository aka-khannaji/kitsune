"""Draw the site's Open Graph card and icons.

Run:  python3 tools/make_og_image.py

A link preview needs a picture before anyone clicks: 1200x630 is the size every
platform crops from, and the icons are what a phone home screen and a browser
tab use. Drawing them here keeps the design in the repo instead of in someone's
screenshot folder.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ART = Path(__file__).resolve().parent.parent / "data" / "art"
BG = (10, 10, 15)
CREAM = (244, 241, 234)
MUTED = (170, 168, 180)
ACCENT = (255, 61, 90)
ACCENT_2 = (255, 138, 61)

SERIF = "/usr/share/fonts/truetype/gentium/Gentium-R.ttf"
SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def gradient(size: tuple[int, int]) -> Image.Image:
    """A dark wash with a warm glow in the top-left, like the site's hero."""
    width, height = size
    base = Image.new("RGB", size, BG)
    glow = Image.new("L", size, 0)
    draw = ImageDraw.Draw(glow)
    for i in range(60, 0, -1):
        radius = int(max(width, height) * i / 60)
        draw.ellipse(
            [-radius // 2, -radius // 2, radius, radius],
            fill=int(46 * (1 - i / 60)),
        )
    warm = Image.new("RGB", size, (255, 106, 26))
    return Image.composite(warm, base, glow.point(lambda v: int(v * 0.55)))


def draw_mark(draw: ImageDraw.ImageDraw, x: int, y: int, size: int) -> None:
    """The fox mask from the favicon: a rounded tile with two ears and eyes."""
    draw.rounded_rectangle([x, y, x + size, y + size], radius=int(size * 0.24), fill=(20, 20, 28), outline=ACCENT, width=max(2, size // 18))
    ear = size * 0.26
    draw.line([(x + size * 0.18, y + size * 0.24), (x + size * 0.34, y + size * 0.42)], fill=ACCENT, width=max(2, size // 26))
    draw.line([(x + size * 0.82, y + size * 0.24), (x + size * 0.66, y + size * 0.42)], fill=ACCENT, width=max(2, size // 26))
    eye = max(2, size // 12)
    draw.ellipse([x + size * 0.32, y + size * 0.5, x + size * 0.32 + eye, y + size * 0.5 + eye], fill=ACCENT)
    draw.ellipse([x + size * 0.6, y + size * 0.5, x + size * 0.6 + eye, y + size * 0.5 + eye], fill=ACCENT)
    draw.line([(x + size * 0.4, y + size * 0.72), (x + size * 0.5, y + size * 0.8), (x + size * 0.6, y + size * 0.72)], fill=ACCENT, width=max(2, size // 26), joint="curve")


def og_card() -> None:
    width, height = 1200, 630
    image = gradient((width, height))
    draw = ImageDraw.Draw(image)

    # accent rule down the left edge
    for i in range(height):
        blend = i / height
        colour = tuple(int(ACCENT[c] * (1 - blend) + ACCENT_2[c] * blend) for c in range(3))
        draw.line([(0, i), (10, i)], fill=colour)

    draw_mark(draw, 96, 92, 104)

    draw.text((224, 106), "KITSUNE", font=font(SERIF, 74), fill=CREAM)
    draw.text((96, 268), "Anime to watch, rate and talk about.", font=font(SERIF, 58), fill=CREAM)
    draw.text(
        (96, 356),
        "Browse by format, audience, genre and story type.",
        font=font(SANS, 30),
        fill=MUTED,
    )
    draw.text(
        (96, 402),
        "Rate what you have seen and find where to watch it in India.",
        font=font(SANS, 30),
        fill=MUTED,
    )
    draw.line([(96, 500), (1104, 500)], fill=(38, 38, 48), width=2)
    draw.text((96, 528), "kitsuneai.onrender.com", font=font(SANS_BOLD, 26), fill=ACCENT_2)
    draw.text((1104, 528), "AniList catalogue · JustWatch availability", font=font(SANS, 22), fill=MUTED, anchor="ra")

    ART.mkdir(parents=True, exist_ok=True)
    image.save(ART / "og-default.png", "PNG", optimize=True)
    print("wrote", ART / "og-default.png", image.size)


def icons() -> None:
    for size, name in ((32, "favicon-32.png"), (180, "apple-touch-icon.png")):
        image = Image.new("RGB", (size, size), BG)
        draw = ImageDraw.Draw(image)
        draw_mark(draw, 1, 1, size - 2)
        image.save(ART / name, "PNG", optimize=True)
        print("wrote", ART / name, image.size)


if __name__ == "__main__":
    og_card()
    icons()
