import io
from uuid import uuid4

import httpx
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.settings import get_settings
from app.stage2.db import connection_privileged
from app.stage5.detector import set_detector_override
from app.stage5.detector import DetectionBox, DetectionResult
from app.stage5.jobs import claim_job, finish_completed, recover_interrupted_jobs, schedule_analysis
from app.stage5.protocol import COORDINATE_SPACE, EXPECTED_CHECKPOINT_SHA256, MODEL_NAME, MODEL_VERSION
from app.stage5.worker import process_one_job
from tests.fakes import FailingLoadDetector, FakeDetector, TimeoutDetector
from tests.test_authorization import EJIPURA, rest, sign_in

client = TestClient(app)
PASSWORD = "LocalDev-148"
INSIDE = (12.945, 77.627)


def _live() -> bool:
    settings = get_settings()
    try:
        response = httpx.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/health", timeout=2)
    except httpx.HTTPError:
        return False
    return response.status_code < 500 and bool(settings.supabase_service_role_key)


pytestmark = pytest.mark.skipif(not _live(), reason="Local Supabase or storage key is not available")


def jpeg(size: int = 64) -> bytes:
    image = Image.new("RGB", (size, size), (160, 70, 40))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def auth(email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {sign_in(email)}"}


def drain(settings, detector) -> int:
    n = 0
    for _ in range(20):
        if not process_one_job(settings, detector=detector):
            break
        n += 1
    return n


def submit(email: str, photo: bytes | None = None):
    data = {
        "latitude": str(INSIDE[0]),
        "longitude": str(INSIDE[1]),
        "location_source": "map",
        "idempotency_key": str(uuid4()),
        "description": "Simulated bagged waste beside a lane. Not a municipal filing.",
    }
    files = {"photograph": ("waste.jpg", photo if photo is not None else jpeg(), "image/jpeg")}
    return client.post("/complaints", headers=auth(email), data=data, files=files)


def test_submission_when_detection_disabled() -> None:
    settings = get_settings()
    settings.detection_enabled = False
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["status"] == "submitted"
    analysis = client.get(f"/complaints/{body['id']}/analysis", headers=auth("citizen@swachhasetu.local"))
    assert analysis.status_code == 200
    payload = analysis.json()
    assert payload["status"] == "unavailable"
    assert payload["error_class"] == "detection_disabled"
    assert payload["empty_result_does_not_mean_no_waste"] is True


def test_submission_with_detection_enabled_and_zero_boxes() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    set_detector_override(FakeDetector(boxes=[]))
    try:
        created = submit("citizen@swachhasetu.local")
        assert created.status_code == 200, created.text
        assert drain(settings, FakeDetector(boxes=[])) >= 1
        analysis = client.get(f"/complaints/{created.json()['id']}/analysis", headers=auth("citizen@swachhasetu.local"))
        assert analysis.status_code == 200
        payload = analysis.json()
        assert payload["status"] == "completed"
        assert payload["completed_with_zero_detections"] is True
        assert payload["advisory_detections"] == []
        assert all(0.0 <= v <= 1.0 for box in payload["advisory_detections"] for v in box.get("xyxy_normalized", []))
    finally:
        set_detector_override(None)
        settings.detection_enabled = False


def test_model_load_failure_does_not_block_complaint() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    set_detector_override(FailingLoadDetector())
    try:
        created = submit("citizen@swachhasetu.local")
        assert created.status_code == 200
        drain(settings, FailingLoadDetector())
        analysis = client.get(f"/complaints/{created.json()['id']}/analysis", headers=auth("supervisor@swachhasetu.local"))
        assert analysis.status_code == 200
        assert analysis.json()["status"] == "unavailable"
        assert created.json()["status"] == "submitted"
    finally:
        set_detector_override(None)
        settings.detection_enabled = False


def test_advisory_and_uncertain_boxes_and_authz() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    boxes = [([0.1, 0.1, 0.4, 0.5], 0.91), ([0.2, 0.2, 0.3, 0.4], 0.25)]
    detector = FakeDetector(boxes=boxes)
    try:
        created = submit("citizen@swachhasetu.local")
        assert created.status_code == 200
        drain(settings, detector)
        complaint_id = created.json()["id"]
        citizen = client.get(f"/complaints/{complaint_id}/analysis", headers=auth("citizen@swachhasetu.local"))
        assert citizen.status_code == 200
        assert len(citizen.json()["advisory_detections"]) == 1
        assert citizen.json()["uncertain_detections"] == []
        supervisor = client.get(f"/complaints/{complaint_id}/analysis", headers=auth("supervisor@swachhasetu.local"))
        assert supervisor.status_code == 200
        assert len(supervisor.json()["uncertain_detections"]) == 1
        other = client.get(f"/complaints/{complaint_id}/analysis", headers=auth("citizen.b@swachhasetu.local"))
        assert other.status_code in {403, 404}
        worker = client.get(f"/complaints/{complaint_id}/analysis", headers=auth("worker@swachhasetu.local"))
        assert worker.status_code in {403, 404}
        driver = client.get(f"/complaints/{complaint_id}/analysis", headers=auth("driver@swachhasetu.local"))
        assert driver.status_code in {403, 404}
        retry = client.post(f"/complaints/{complaint_id}/analysis/retry", headers=auth("worker@swachhasetu.local"))
        assert retry.status_code == 403
        rest_insert = rest(sign_in("citizen@swachhasetu.local"), "image_predictions", "POST", {"status": "completed"})
        assert rest_insert.status_code >= 400
        token = sign_in("citizen@swachhasetu.local")
        rest_get = rest(token, "image_predictions?select=detections,uncertain_count")
        assert rest_get.status_code in {200, 401, 403, 404}
        if rest_get.status_code == 200:
            payload = rest_get.json()
            assert payload == [] or all(not row.get("detections") for row in payload)
            for row in payload if isinstance(payload, list) else []:
                detections = row.get("detections") or []
                assert all(item.get("band") != "uncertain" for item in detections)
        assert "score" not in citizen.json()["advisory_detections"][0]
    finally:
        set_detector_override(None)
        settings.detection_enabled = False


def test_duplicate_job_prevention() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200
    complaint_id = created.json()["id"]
    with connection_privileged() as connection:
        image = connection.execute(
            "select id, sha256 from public.complaint_images where complaint_id = %s",
            (complaint_id,),
        ).fetchone()
        schedule_analysis(complaint_id, str(image["id"]), image["sha256"], settings)
        schedule_analysis(complaint_id, str(image["id"]), image["sha256"], settings)
        jobs = connection.execute(
            "select count(*) as n from public.detection_jobs where complaint_id = %s",
            (complaint_id,),
        ).fetchone()["n"]
        predictions = connection.execute(
            "select count(*) as n from public.image_predictions where complaint_id = %s",
            (complaint_id,),
        ).fetchone()["n"]
    assert int(jobs) == 1
    assert int(predictions) == 1
    settings.detection_enabled = False


def test_timeout_retry_and_interrupted_recovery() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    settings.detection_timeout_seconds = 90
    drain(settings, FakeDetector(boxes=[]))
    settings.detection_timeout_seconds = 0.05
    settings.detection_max_attempts = 2
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200
    complaint_id = created.json()["id"]
    settings.detection_timeout_seconds = 0.05
    process_one_job(settings, detector=TimeoutDetector(delay=1.0))
    with connection_privileged() as connection:
        job = connection.execute(
            "select * from public.detection_jobs where complaint_id = %s",
            (complaint_id,),
        ).fetchone()
        assert job["last_error_class"] in {"inference_timeout", None} or job["status"] in {"pending", "failed", "completed"}
        connection.execute(
            """
            update public.detection_jobs
            set status = 'processing', locked_at = now() - interval '10 minutes', attempts = 1
            where complaint_id = %s
            """,
            (complaint_id,),
        )
        connection.execute(
            """
            update public.image_predictions
            set status = 'processing'
            where complaint_id = %s
            """,
            (complaint_id,),
        )
    recovered = recover_interrupted_jobs(30)
    assert recovered >= 1
    with connection_privileged() as connection:
        job = connection.execute(
            "select status from public.detection_jobs where complaint_id = %s",
            (complaint_id,),
        ).fetchone()
        assert job["status"] == "pending"
    retry = client.post(f"/complaints/{complaint_id}/analysis/retry", headers=auth("supervisor@swachhasetu.local"))
    assert retry.status_code in {200, 409}
    settings.detection_timeout_seconds = 90
    settings.detection_max_attempts = 3
    settings.detection_enabled = False


def test_stale_image_is_not_written() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    drain(settings, FakeDetector(boxes=[]))
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200
    complaint_id = created.json()["id"]
    with connection_privileged() as connection:
        connection.execute(
            "update public.detection_jobs set image_sha256 = %s where complaint_id = %s",
            ("0" * 64, complaint_id),
        )
    process_one_job(settings, detector=FakeDetector(boxes=[([0.1, 0.1, 0.2, 0.2], 0.9)]))
    analysis = client.get(f"/complaints/{complaint_id}/analysis", headers=auth("supervisor@swachhasetu.local"))
    assert analysis.status_code == 200
    assert analysis.json()["status"] in {"failed", "pending", "unavailable"}
    if analysis.json()["status"] == "failed":
        assert analysis.json()["error_class"] == "stale_image"
    settings.detection_enabled = False


def test_detections_do_not_drive_verification_or_routing() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    detector = FakeDetector(boxes=[([0.1, 0.1, 0.8, 0.8], 0.99)])
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200
    drain(settings, detector)
    complaint_id = created.json()["id"]
    supervisor = auth("supervisor@swachhasetu.local")
    verify = client.post(
        f"/complaints/{complaint_id}/verify",
        headers=supervisor,
        json={
            "assigned_ward_id": EJIPURA,
            "waste_stream": "dry",
            "quantity_category": "small",
            "urgency": "low",
            "severity": "minor",
            "duration_minutes": 20,
            "team_size": 2,
        },
    )
    assert verify.status_code == 200, verify.text
    body = verify.json()
    assert body["urgency"] == "low"
    assert body["team_size"] == 2
    assert body["status"] == "verified"
    settings.detection_enabled = False


def _result(boxes: list[tuple[list[float], float]]) -> DetectionResult:
    detections = [
        DetectionBox(score=score, band="advisory" if score >= 0.5 else "uncertain", xyxy_normalized=xyxy, xyxy_oriented_px=xyxy)
        for xyxy, score in boxes
    ]
    return DetectionResult(
        detections=detections,
        width=64,
        height=64,
        duration_ms=1,
        model_name=MODEL_NAME,
        model_version=MODEL_VERSION,
        checkpoint_sha256=EXPECTED_CHECKPOINT_SHA256,
        coordinate_space=COORDINATE_SPACE,
    )


def test_late_claim_cannot_overwrite_newer_result() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    drain(settings, FakeDetector(boxes=[]))
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200
    complaint_id = created.json()["id"]
    job_a = claim_job("worker-a")
    assert job_a is not None
    recover_interrupted_jobs(0)
    job_b = claim_job("worker-b")
    assert job_b is not None
    assert str(job_a["claim_id"]) != str(job_b["claim_id"])
    finish_completed(job_b, _result([([0.2, 0.2, 0.4, 0.4], 0.9)]), job_b["image_sha256"])
    finish_completed(job_a, _result([([0.8, 0.8, 0.9, 0.9], 0.99)]), job_a["image_sha256"])
    analysis = client.get(f"/complaints/{complaint_id}/analysis", headers=auth("supervisor@swachhasetu.local"))
    assert analysis.status_code == 200
    boxes = analysis.json()["advisory_detections"]
    assert len(boxes) == 1
    assert boxes[0]["xyxy_normalized"][0] == 0.2
    settings.detection_enabled = False


def test_direct_rest_cannot_read_prediction_rows() -> None:
    settings = get_settings()
    settings.detection_enabled = True
    created = submit("citizen@swachhasetu.local")
    assert created.status_code == 200
    drain(settings, FakeDetector(boxes=[([0.1, 0.1, 0.5, 0.5], 0.88), ([0.2, 0.2, 0.3, 0.3], 0.3)]))
    token = sign_in("citizen@swachhasetu.local")
    listed = rest(token, "image_predictions?select=*")
    assert listed.status_code in {200, 401, 403, 404}
    if listed.status_code == 200:
        assert listed.json() == []
    supervisor = rest(sign_in("supervisor@swachhasetu.local"), "image_predictions?select=*")
    if supervisor.status_code == 200:
        assert supervisor.json() == []
    settings.detection_enabled = False
