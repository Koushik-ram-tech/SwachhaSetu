from __future__ import annotations

from PIL import Image


def dhash64(image: Image.Image, hash_size: int = 8) -> int:
    grey = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(grey.getdata())
    bits = 0
    bit = 0
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            left = pixels[row_start + col]
            right = pixels[row_start + col + 1]
            if left > right:
                bits |= 1 << bit
            bit += 1
    return bits


def hamming64(a: int, b: int) -> int:
    return (a ^ b).bit_count()
