import io

from PIL import Image

from app.stage4.images import ImageRejected, prepare_complaint_image


def _jpeg(size: int = 48) -> bytes:
    image = Image.new("RGB", (size, size), (12, 80, 40))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def test_reencodes_and_rejects_invalid_payloads() -> None:
    body, content_type, width, height, digest = prepare_complaint_image(_jpeg(), "image/gif")
    assert content_type == "image/jpeg"
    assert width == 48 and height == 48
    assert len(digest) == 64
    try:
        prepare_complaint_image(b"not-an-image", "image/jpeg")
        raise AssertionError("expected rejection")
    except ImageRejected:
        pass
    try:
        prepare_complaint_image(b"0" * (5 * 1024 * 1024 + 1), "image/jpeg")
        raise AssertionError("expected rejection")
    except ImageRejected as exc:
        assert exc.status_code == 413
