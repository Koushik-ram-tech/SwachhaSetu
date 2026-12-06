from pathlib import Path

from PIL import Image, ImageOps


def open_taco_rgb(path: Path) -> Image.Image:
    """Open a TACO JPEG as display-oriented RGB so boxes match the official JSON."""
    with Image.open(path) as image:
        oriented = ImageOps.exif_transpose(image)
        return oriented.convert("RGB")
