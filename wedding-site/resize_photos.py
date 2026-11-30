"""Shrink phone photos for the web.

Usage:
    pip install pillow
    python resize_photos.py

Put your original photos in a folder called photos_src/ next to this script.
Resized copies (max 1600px wide, JPEG) are written to static/images/.
Originals are never modified.
"""
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).parent
SRC = ROOT / "photos_src"
OUT = ROOT / "static" / "images"
MAX_WIDTH = 1600
QUALITY = 82
EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic", ".webp"}


def main() -> None:
    if not SRC.exists():
        raise SystemExit(f"Create the folder {SRC} and put your photos in it first.")
    OUT.mkdir(parents=True, exist_ok=True)

    for path in sorted(SRC.iterdir()):
        if path.suffix.lower() not in EXTENSIONS:
            continue
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img)  # respect phone rotation
            if img.width > MAX_WIDTH:
                height = round(img.height * MAX_WIDTH / img.width)
                img = img.resize((MAX_WIDTH, height), Image.LANCZOS)
            target = OUT / (path.stem + ".jpg")
            img.convert("RGB").save(target, "JPEG", quality=QUALITY, optimize=True)
            print(f"  {path.name} -> {target.relative_to(ROOT)} ({target.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
