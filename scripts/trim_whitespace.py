"""Trim the blank white strip below the page footer in screenshots (needs Pillow; optional)."""
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops
except ImportError:  # Pillow is optional
    sys.exit(0)

for p in Path(sys.argv[1] if len(sys.argv) > 1 else "docs/screenshots").glob("*.png"):
    im = Image.open(p).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bbox = ImageChops.difference(im, bg).getbbox()
    if bbox:
        im.crop((0, 0, im.width, bbox[3])).save(p, optimize=True)
