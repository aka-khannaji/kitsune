"""Make the small WebP files the cards actually render.

A poster is stored at 420x592 and shown in a card about 104 CSS pixels wide, so
on a 2x screen it never needs more than ~220 pixels. Serving the original wasted
most of the bytes. This writes one small WebP next to each original:

    <id>-poster.jpg  ->  <id>-poster-sm.webp   (220 px wide)
    <id>-banner.jpg  ->  <id>-banner-sm.webp   (900 px wide)

Run it after the seed downloads new artwork:

    python3 tools/make_image_variants.py
"""
from __future__ import annotations

import pathlib

from PIL import Image

ART = pathlib.Path(__file__).resolve().parent.parent / "data" / "art"
SIZES = {"poster": 220, "banner": 900}


def build(path: pathlib.Path) -> bool:
    kind = "poster" if "-poster" in path.name else "banner" if "-banner" in path.name else None
    if kind is None:
        return False
    target = path.with_name(path.stem + "-sm.webp")
    if target.exists() and target.stat().st_mtime >= path.stat().st_mtime:
        return False
    with Image.open(path) as image:
        image = image.convert("RGB")
        width = SIZES[kind]
        height = round(image.height * width / image.width)
        image = image.resize((width, height), Image.LANCZOS)
        image.save(target, "WEBP", quality=72, method=6)
    return True


if __name__ == "__main__":
    made = sum(1 for file in sorted(ART.glob("*.jpg")) if build(file))
    total = sum(file.stat().st_size for file in ART.glob("*-sm.webp"))
    print(f"wrote {made} variants, {total / 1024:.0f} KiB total")
