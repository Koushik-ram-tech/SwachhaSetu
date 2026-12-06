from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.test_authorization import sign_in
from tests.test_stage7_duplicates import _live

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[2]


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


@pytest.mark.skipif(not _live(), reason="Local Supabase is not available")
def test_scenario_picker_omits_recovery_rows_and_stays_capped() -> None:
    supervisor = auth("supervisor@swachhasetu.local")
    full = client.get("/scenarios", headers=supervisor)
    picker = client.get("/scenarios?for_picker=true", headers=supervisor)
    assert full.status_code == 200, full.text
    assert picker.status_code == 200, picker.text
    full_codes = [row["code"] for row in full.json()]
    picker_codes = [row["code"] for row in picker.json()]
    assert len(picker_codes) <= 40
    assert all(not code.startswith("ops-recovery-") for code in picker_codes)
    recovery = [code for code in full_codes if code.startswith("ops-recovery-")]
    if recovery:
        assert recovery[0] not in picker_codes
        recovered = next(row for row in full.json() if row["code"] == recovery[0])
        included = client.get(
            f"/scenarios?for_picker=true&include_id={recovered['id']}",
            headers=supervisor,
        )
        assert included.status_code == 200
        assert recovered["id"] in {row["id"] for row in included.json()}
    if "hand-checked-1" in full_codes:
        assert "hand-checked-1" in picker_codes


def test_academic_hosting_files_do_not_copy_weights() -> None:
    dockerfile = (ROOT / "backend" / "Dockerfile").read_text()
    inference = (ROOT / "backend" / "Dockerfile.inference").read_text()
    compose = (ROOT / "compose.academic.yaml").read_text()
    hosted = (ROOT / "compose.hosted.yaml").read_text()
    render = (ROOT / "render.yaml").read_text()
    nginx = (ROOT / "frontend" / "nginx.conf").read_text()
    caddy = (ROOT / "deploy" / "Caddyfile").read_text()
    seed = (ROOT / "supabase" / "seed.hosted.sql").read_text()
    assert "best.pt" not in dockerfile
    assert "COPY" in dockerfile
    assert "best.pt" not in inference
    assert "Do not COPY checkpoints" in inference or "Do not COPY checkpoints" in dockerfile
    assert "DETECTION_ENABLED" in compose
    assert "false" in compose
    assert "8000:8000" not in hosted
    assert "5432" not in hosted
    assert "/weights/inference_only.pt" in hosted
    assert "plan: free" in render
    assert "DETECTION_ENABLED" in render
    assert "deny all" in nginx
    assert "@weights" in caddy
    assert "crypt(" not in seed
    assert "insert_local_user" not in seed


def test_inference_only_artifact_loads_when_torch_present() -> None:
    import sys

    try:
        import torch  # noqa: F401
    except ImportError:
        site = ROOT / "ml/.venv/lib/python3.11/site-packages"
        if site.is_dir():
            sys.path.insert(0, str(site))
        try:
            import torch  # noqa: F401
        except ImportError:
            pytest.skip("torch is not available")
    from app.stage5.detector import ResNetDetector, sha256_file
    from app.stage5.protocol import EXPECTED_CHECKPOINT_SHA256, MODEL_NAME

    source = ROOT / "data/cache/stage5/runs/baseline_resnet50/best.pt"
    dest = ROOT / "data/cache/stage5/runs/baseline_resnet50/inference_only.pt"
    if not source.is_file() or sha256_file(source) != EXPECTED_CHECKPOINT_SHA256:
        pytest.skip("locked training checkpoint is not present")
    if not dest.is_file():
        pytest.skip("inference artifact has not been exported yet")
    from PIL import Image
    import io

    detector = ResNetDetector(dest, EXPECTED_CHECKPOINT_SHA256, device="cpu")
    image = Image.new("RGB", (96, 96), (20, 40, 60))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    result = detector.analyze(buffer.getvalue())
    assert result.model_name == MODEL_NAME
    assert result.checkpoint_sha256 == EXPECTED_CHECKPOINT_SHA256
    assert dest.stat().st_size < source.stat().st_size


def test_inference_dockerfile_pins_one_worker() -> None:
    inference = (ROOT / "backend" / "Dockerfile.inference").read_text()
    assert "--workers\", \"1\"" in inference
    assert "limit-concurrency" in inference


@pytest.mark.skipif(not _live(), reason="Local Supabase is not available")
def test_detection_allowlist_skips_unauthorized_reporters() -> None:
    from app.settings import get_settings
    from tests.test_stage4_complaints import jpeg, submit

    settings = get_settings()
    previous_enabled = settings.detection_enabled
    previous_allow = settings.detection_allowed_emails
    settings.detection_enabled = True
    settings.detection_allowed_emails = "supervisor@swachhasetu.local"
    try:
        created = submit("citizen@swachhasetu.local", lat=12.945, lng=77.627, photo=jpeg(61))
        assert created.status_code == 200, created.text
        analysis = client.get(
            f"/complaints/{created.json()['id']}/analysis",
            headers=auth("citizen@swachhasetu.local"),
        )
        assert analysis.status_code == 200, analysis.text
        body = analysis.json()
        assert body["status"] == "unavailable"
        assert body.get("error_class") == "detection_not_authorized"
    finally:
        settings.detection_enabled = previous_enabled
        settings.detection_allowed_emails = previous_allow
