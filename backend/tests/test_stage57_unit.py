import hashlib
import io
from pathlib import Path

import pytest
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.stage4.images import ImageRejected, prepare_complaint_image
from app.stage5.detector import DetectorError, DetectorUnavailable, ResNetDetector, decode_oriented_rgb, reset_loaded_detector
from app.stage5.present import public_analysis
from app.stage5.protocol import score_band

client = TestClient(app)


def _jpeg(size: int = 48, color=(12, 80, 40)) -> bytes:
    image = Image.new("RGB", (size, size), color)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def test_score_band_boundaries() -> None:
    assert score_band(0.50) == "advisory"
    assert score_band(0.75) == "advisory"
    assert score_band(0.25) == "uncertain"
    assert score_band(0.4999) == "uncertain"
    assert score_band(0.2499) == "suppressed"
    assert score_band(0.0) == "suppressed"


def test_health_with_detection_disabled() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_exif_orientation_applied_before_store() -> None:
    image = Image.new("RGB", (40, 80), (200, 10, 10))
    exif = image.getexif()
    exif[274] = 6
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    body, _, width, height, _ = prepare_complaint_image(buffer.getvalue(), "image/jpeg")
    assert (width, height) == (80, 40)
    stored = Image.open(io.BytesIO(body))
    assert stored.size == (80, 40)


def test_corrupt_and_truncated_images_rejected() -> None:
    with pytest.raises(ImageRejected):
        prepare_complaint_image(b"not-an-image", "image/jpeg")
    jpeg = _jpeg()
    with pytest.raises(ImageRejected):
        prepare_complaint_image(jpeg[:40], "image/jpeg")


def test_unsupported_and_oversized_rejected() -> None:
    gif = Image.new("RGB", (48, 48), (1, 2, 3))
    buffer = io.BytesIO()
    gif.save(buffer, format="GIF")
    with pytest.raises(ImageRejected):
        prepare_complaint_image(buffer.getvalue(), "image/gif")
    with pytest.raises(ImageRejected) as exc:
        prepare_complaint_image(b"0" * (5 * 1024 * 1024 + 1), "image/jpeg")
    assert exc.value.status_code == 413


def test_checkpoint_hash_mismatch(tmp_path: Path) -> None:
    reset_loaded_detector()
    fake = tmp_path / "best.pt"
    fake.write_bytes(b"not-a-checkpoint")
    detector = ResNetDetector(fake, expected_sha256="0" * 64, device="cpu")
    with pytest.raises(DetectorUnavailable) as exc:
        detector.ensure_loaded()
    assert exc.value.error_class == "checkpoint_hash_mismatch"


def test_missing_checkpoint(tmp_path: Path) -> None:
    detector = ResNetDetector(tmp_path / "missing.pt", expected_sha256="0" * 64, device="cpu")
    with pytest.raises(DetectorUnavailable) as exc:
        detector.ensure_loaded()
    assert exc.value.error_class == "checkpoint_missing"


def test_decode_rejects_corrupt_payload() -> None:
    with pytest.raises(DetectorError) as exc:
        decode_oriented_rgb(b"nope")
    assert exc.value.error_class == "image_unreadable"


def test_completed_zero_detections_distinct_from_failure() -> None:
    row = {
        "status": "completed",
        "complaint_id": "11111111-1111-4111-8111-111111111111",
        "image_sha256": "a" * 64,
        "detections": [],
        "advisory_count": 0,
        "uncertain_count": 0,
        "suppressed_count": 3,
        "duration_ms": 12,
        "error_class": None,
        "error_message": None,
        "model_name": "resnet",
        "model_version": "epoch-7",
        "checkpoint_sha256": "b" * 64,
        "image_width_px": 64,
        "image_height_px": 64,
        "coordinate_space": "oriented_normalized_xyxy",
    }
    payload = public_analysis(row, staff=True)
    assert payload["status"] == "completed"
    assert payload["completed_with_zero_detections"] is True
    assert payload["empty_result_does_not_mean_no_waste"] is True
    failed = public_analysis({**row, "status": "failed", "error_class": "inference_failed"}, staff=True)
    assert failed["completed_with_zero_detections"] is False
    assert failed["status"] == "failed"


def test_citizen_payload_collapses_uncertain() -> None:
    row = {
        "status": "completed",
        "complaint_id": "11111111-1111-4111-8111-111111111111",
        "image_sha256": "a" * 64,
        "detections": [
            {"score": 0.9, "band": "advisory", "xyxy_normalized": [0.1, 0.1, 0.4, 0.4]},
            {"score": 0.3, "band": "uncertain", "xyxy_normalized": [0.5, 0.5, 0.6, 0.6]},
        ],
        "advisory_count": 1,
        "uncertain_count": 1,
        "suppressed_count": 0,
        "duration_ms": 12,
        "error_class": None,
        "error_message": None,
        "checkpoint_sha256": "b" * 64,
        "image_width_px": 64,
        "image_height_px": 64,
        "coordinate_space": "oriented_normalized_xyxy",
    }
    citizen = public_analysis(row, staff=False)
    assert len(citizen["advisory_detections"]) == 1
    assert citizen["uncertain_detections"] == []
    assert citizen["uncertain_collapsed_by_default"] is True
    staff = public_analysis(row, staff=True)
    assert len(staff["uncertain_detections"]) == 1


def test_normalized_boxes_in_unit_interval() -> None:
    from app.stage5.detector import _normalize_box

    box = _normalize_box(-10, -4, 80, 90, 64, 64)
    assert box[0] == 0.0 and box[1] == 0.0
    assert box[2] == 1.0 and box[3] == 1.0


def test_sha256_helper_matches_hashlib(tmp_path: Path) -> None:
    from app.stage5.detector import sha256_file

    path = tmp_path / "x.bin"
    path.write_bytes(b"abc")
    assert sha256_file(path) == hashlib.sha256(b"abc").hexdigest()
