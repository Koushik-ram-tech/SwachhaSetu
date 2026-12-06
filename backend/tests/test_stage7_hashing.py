import io

from PIL import Image

from app.stage7.hashing import hamming_hex, perceptual_dhash


def _image(kind: str) -> Image.Image:
    image = Image.new("RGB", (64, 64), (10, 10, 10))
    pixels = image.load()
    for x in range(64):
        for y in range(64):
            if kind == "stripes":
                pixels[x, y] = (200, 30, 30) if x % 8 < 4 else (30, 30, 200)
            elif kind == "stripes_soft":
                pixels[x, y] = (210, 30, 30) if x % 8 < 4 else (30, 30, 210)
            else:
                value = (x * 13 + y * 29) % 256
                pixels[x, y] = (value, 255 - value, (x * y) % 256)
    return image


def test_dhash_is_stable_and_separates_patterns() -> None:
    left = perceptual_dhash(_image("stripes"))
    again = perceptual_dhash(_image("stripes"))
    soft = perceptual_dhash(_image("stripes_soft"))
    noise = perceptual_dhash(_image("noise"))
    assert left == again
    assert len(left) == 16
    assert hamming_hex(left, soft) is not None
    assert hamming_hex(left, soft) <= 8
    assert hamming_hex(left, noise) > 8


def test_hamming_rejects_invalid_hex() -> None:
    assert hamming_hex("zz", "00") is None
    assert hamming_hex(None, "00") is None
    buffer = io.BytesIO()
    _image("stripes").save(buffer, format="JPEG")
    assert buffer.tell() > 0
