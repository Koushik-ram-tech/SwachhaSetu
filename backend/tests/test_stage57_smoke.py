"""Real ResNet-50 checkpoint smoke. Uses a synthetic JPEG, never taco1_test.json."""

from __future__ import annotations

import io
from pathlib import Path
from uuid import uuid4

import pytest
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.settings import get_settings
from app.stage5.detector import ResNetDetector, sha256_file
from app.stage5.protocol import EXPECTED_CHECKPOINT_SHA256, MODEL_NAME
from app.stage5.worker import process_one_job

ROOT = Path(__file__).resolve().parents[2]
CHECKPOINT = ROOT / "data/cache/stage5/runs/baseline_resnet50/best.pt"


def _maybe_use_ml_torch() -> None:
    import sys

    try:
        import torch  # noqa: F401
        return
    except ImportError:
        site = ROOT / "ml/.venv/lib/python3.11/site-packages"
        if site.is_dir():
            sys.path.insert(0, str(site))


def _torch_ready() -> bool:
    _maybe_use_ml_torch()
    try:
        import torch  # noqa: F401
        import torchvision  # noqa: F401
    except ImportError:
        return False
    return CHECKPOINT.is_file() and sha256_file(CHECKPOINT) == EXPECTED_CHECKPOINT_SHA256


pytestmark = pytest.mark.skipif(not _torch_ready(), reason="ResNet checkpoint or torch is not available in this process")


def synthetic_jpeg() -> bytes:
    image = Image.new("RGB", (96, 96), (30, 90, 40))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()


def test_real_checkpoint_inference_on_synthetic_image() -> None:
    detector = ResNetDetector(CHECKPOINT, EXPECTED_CHECKPOINT_SHA256, device="cpu")
    result = detector.analyze(synthetic_jpeg())
    assert result.model_name == MODEL_NAME
    assert result.checkpoint_sha256 == EXPECTED_CHECKPOINT_SHA256
    assert result.width == 96 and result.height == 96
    for box in result.advisory + result.uncertain:
        assert len(box.xyxy_normalized) == 4
        assert all(0.0 <= v <= 1.0 for v in box.xyxy_normalized)
        assert box.xyxy_normalized[0] <= box.xyxy_normalized[2]
        assert box.xyxy_normalized[1] <= box.xyxy_normalized[3]


def test_real_checkpoint_e2e_when_supabase_live() -> None:
    import httpx

    from tests.test_authorization import sign_in

    settings = get_settings()
    try:
        health = httpx.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/health", timeout=2)
    except httpx.HTTPError:
        pytest.skip("Local Supabase is not running")
    if health.status_code >= 500 or not settings.supabase_service_role_key:
        pytest.skip("Local Supabase is not running")
    previous = settings.detection_enabled
    settings.detection_enabled = True
    settings.detection_checkpoint = str(CHECKPOINT)
    settings.detection_device = "cpu"
    client = TestClient(app)
    token = sign_in("citizen@swachhasetu.local")
    data = {
        "latitude": "12.945",
        "longitude": "77.627",
        "location_source": "map",
        "idempotency_key": str(uuid4()),
        "description": "Synthetic smoke photograph. Not a municipal filing.",
    }
    files = {"photograph": ("smoke.jpg", synthetic_jpeg(), "image/jpeg")}
    try:
        created = client.post("/complaints", headers={"Authorization": f"Bearer {token}"}, data=data, files=files)
        assert created.status_code == 200, created.text
        assert created.json()["status"] == "submitted"
        detector = ResNetDetector(CHECKPOINT, EXPECTED_CHECKPOINT_SHA256, device="cpu")
        processed = False
        for _ in range(20):
            if not process_one_job(settings, detector=detector):
                break
            processed = True
        assert processed is True
        analysis = client.get(
            f"/complaints/{created.json()['id']}/analysis",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert analysis.status_code == 200
        payload = analysis.json()
        assert payload["status"] == "completed"
        assert payload["empty_result_does_not_mean_no_waste"] is True
        assert payload["checkpoint_sha256"] == EXPECTED_CHECKPOINT_SHA256
        assert payload["completed_with_zero_detections"] in {True, False}
    finally:
        settings.detection_enabled = previous
