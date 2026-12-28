"""Draw the app icons from the site's own fox mark.

Run it with:  python3 frontend/scripts/make-icons.py
(Needs Pillow. Writes into frontend/public/icons/.)

The mark is the one in the nav bar - the same polygon and the same two eyes,
taken from the SVG in NavBar.jsx and index.html - so the installed app shows
the fox rather than a stretched favicon. Nothing here is drawn by hand at a
particular size: one function takes a canvas size and a scale, and every icon
is that function with different numbers.

Two shapes are produced:
  * "any" icons, with the mark filling most of the canvas;
  * a maskable icon, where the mark sits inside the middle 60% so Android's
    circular or squircle mask never crops it.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "public" / "icons"

BG = (10, 10, 15)  # #0a0a0f, the site's background and theme colour
ACCENT = (255, 47, 86)  # #ff2f56
INK = (246, 241, 232)  # #f6f1e8, the site's text colour

# The fox outline from NavBar.jsx, in the SVG's own 32x32 coordinates.
FOX = [(4, 6), (11, 10), (21, 10), (28, 6), (26, 17), (16, 28), (6, 17)]
EYES = [((12, 15), 1.6), ((20, 15), 1.6)]


def draw_icon(size: int, scale: float, background=BG, rounded: bool = False) -> Image.Image:
    """One square icon: the fox mark centred, `scale` of the canvas wide."""
    image = Image.new("RGBA", (size, size), background + (255,))
    if rounded:
        # iOS masks the icon itself; a rounded preview is only for the favicon.
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=size // 5, fill=255)
        image.putalpha(mask)

    draw = ImageDraw.Draw(image)
    unit = size * scale / 32.0
    offset = (size - unit * 32) / 2.0
    points = [(offset + x * unit, offset + y * unit) for x, y in FOX]
    width = max(2, round(unit * 2.2))
    draw.line(points + [points[0]], fill=ACCENT, width=width, joint="curve")

    for (x, y), radius in EYES:
        cx, cy = offset + x * unit, offset + y * unit
        r = unit * radius
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT)
    return image


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    icons = {
        "icon-192.png": draw_icon(192, 0.72),
        "icon-512.png": draw_icon(512, 0.72),
        # Maskable: Android crops to a circle/squircle, so the art lives inside
        # the safe zone (the middle 80%, and the mark here is 60%).
        "icon-maskable-512.png": draw_icon(512, 0.60),
        "apple-touch-icon-180.png": draw_icon(180, 0.72),
    }
    for name, image in icons.items():
        path = OUT / name
        image.save(path, "PNG", optimize=True)
        print(f"{path}  {image.size[0]}x{image.size[1]}  {path.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
