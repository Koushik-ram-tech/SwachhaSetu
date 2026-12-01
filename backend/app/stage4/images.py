from __future__ import annotations

import hashlib
import io

from PIL import Image, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
MAX_EDGE = 4096
MIN_EDGE = 32
ALLOWED = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


class ImageRejected(Exception):
    def __init__(self, message: str, status_code: int = 422) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def prepare_complaint_image(payload: bytes, declared_type: str | None) -> tuple[bytes, str, int, int, str]:
    if len(payload) > MAX_BYTES:
        raise ImageRejected("The photograph is larger than 5 MB.", status_code=413)
    if len(payload) < 32:
        raise ImageRejected("The photograph is empty or too small.")
    try:
        image = Image.open(io.BytesIO(payload))
        image.load()
    except UnidentifiedImageError as exc:
        raise ImageRejected("That file is not a supported photograph.") from exc
    fmt = (image.format or "").upper()
    if fmt not in ALLOWED:
        raise ImageRejected("Use a JPEG, PNG, or WebP photograph.")
    width, height = image.size
    if width < MIN_EDGE or height < MIN_EDGE:
        raise ImageRejected("The photograph is too small to review.")
    if width > MAX_EDGE or height > MAX_EDGE:
        raise ImageRejected("The photograph is too large. Use an image under 4096 pixels.")
    converted = image.convert("RGB") if image.mode not in {"RGB", "L"} else image.convert("RGB")
    buffer = io.BytesIO()
    converted.save(buffer, format="JPEG", quality=88, optimize=True, exif=b"")
    body = buffer.getvalue()
    digest = hashlib.sha256(body).hexdigest()
    return body, "image/jpeg", converted.size[0], converted.size[1], digest
